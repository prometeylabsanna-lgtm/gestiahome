from django.contrib import admin, messages
from django.db import transaction
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils import timezone

from src.commerce import brand_mail
from src.commerce.models import (
    EmailSubscriber,
    Inquiry,
    NovaPoshtaCity,
    NovaPoshtaSyncState,
    NovaPoshtaWarehouse,
    Order,
    OrderItem,
)
from src.commerce.stock_hold import rehold_stock
from src.core.admin_actions import ORDER_STATUS_ACTIONS
from src.core.admin_base import GestiaModelAdmin, GestiaTabularInline
from unfold.decorators import action as unfold_action


class OrderItemInline(GestiaTabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("sku", "name", "qty", "unit_price")
    can_delete = False


@admin.register(Order)
class OrderAdmin(GestiaModelAdmin):
    list_display = (
        "number",
        "source",
        "customer_name",
        "phone",
        "total",
        "currency",
        "payment_status",
        "shipping_status",
        "stock_short",
        "created_at",
    )
    list_filter = (
        "source",
        "payment_status",
        "shipping_status",
        "payment_method",
        "delivery_method",
        "currency",
    )
    search_fields = ("number", "customer_name", "phone", "email", "ttn", "items__sku")
    readonly_fields = (
        "number",
        "created_at",
        "total",
        "payment_ref",
        "payment_url",
        "payment_txn",
        "payment_raw_status",
        "paid_at",
        "stock_short",
        "confirm_email_sent_at",
        "shipped_email_sent_at",
    )
    inlines = [OrderItemInline]
    date_hierarchy = "created_at"
    actions = (
        "confirm_payment_manually",
        "mark_shipped",
        "send_shipped_notice_bulk",
    ) + ORDER_STATUS_ACTIONS
    actions_detail = ["send_shipped_notice_detail"]

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj is not None and obj.payment_method == Order.Payment.CARD:
            for name in ("payment_status", "payment_method", "currency"):
                if name not in fields:
                    fields.append(name)
        return fields

    def has_send_shipped_notice_permission(self, request, obj=None):
        return request.user.has_perm("commerce.change_order")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        changed = set(form.changed_data)
        if obj.shipping_status != Order.Shipping.SHIPPED:
            return
        if not changed & {"shipping_status", "ttn"}:
            return
        self._shipped_after_save(request, obj)

    def _shipped_after_save(self, request, order):
        if order.shipped_email_sent_at is not None:
            return
        if not order.ttn:
            self.message_user(
                request,
                f"Замовлення {order.number}: статус «Відправлено» збережено, але лист не надіслано. "
                "Вкажіть номер накладної (ТТН) і натисніть «Надіслати сповіщення про відправку».",
                messages.WARNING,
            )
            return
        if not order.email:
            self.message_user(
                request,
                f"Замовлення {order.number}: у клієнта немає електронної пошти, лист не надіслано.",
                messages.WARNING,
            )
            return
        brand_mail.schedule_shipped_notice(order.pk)
        self.message_user(
            request,
            f"Замовлення {order.number}: лист про відправку буде надіслано клієнту.",
            messages.INFO,
        )

    @admin.action(description="Статус: Відправлено")
    def mark_shipped(self, request, queryset):
        updated = 0
        for order in queryset:
            if order.shipping_status != Order.Shipping.SHIPPED:
                order.shipping_status = Order.Shipping.SHIPPED
                order.save(update_fields=["shipping_status"])
                self.log_change(request, order, "Статус: Відправлено")
            updated += 1
            self._shipped_after_save(request, order)
        self.message_user(request, f"Оновлено {updated} записів", messages.SUCCESS)

    def _send_notice(self, request, orders):
        sent = 0
        no_ttn = []
        no_email = []
        for order in orders:
            if not order.ttn:
                no_ttn.append(order.number)
            elif not order.email:
                no_email.append(order.number)
            else:
                brand_mail.schedule_shipped_notice(order.pk, force=True)
                self.log_change(request, order, "Надіслано сповіщення про відправку")
                sent += 1
        if no_ttn:
            self.message_user(
                request,
                "Без номера накладної (ТТН) лист не надсилається: " + ", ".join(no_ttn),
                messages.ERROR,
            )
        if no_email:
            self.message_user(
                request,
                "Немає електронної пошти клієнта: " + ", ".join(no_email),
                messages.ERROR,
            )
        if sent:
            self.message_user(request, f"Сповіщень про відправку надіслано: {sent}", messages.SUCCESS)
        return sent

    @admin.action(
        permissions=["send_shipped_notice"],
        description="Надіслати сповіщення про відправку",
    )
    def send_shipped_notice_bulk(self, request, queryset):
        self._send_notice(request, list(queryset))

    @unfold_action(
        description="Надіслати сповіщення про відправку",
        permissions=["send_shipped_notice"],
    )
    def send_shipped_notice_detail(self, request, object_id):
        order = Order.objects.filter(pk=object_id).first()
        if order is not None:
            self._send_notice(request, [order])
        return HttpResponseRedirect(reverse("admin:commerce_order_change", args=[object_id]))

    def has_confirm_payment_manually_permission(self, request):
        return request.user.has_perm("commerce.confirm_payment_manually")

    @admin.action(
        permissions=["confirm_payment_manually"],
        description="Підтвердити оплату вручну",
    )
    def confirm_payment_manually(self, request, queryset):
        confirmed = 0
        skipped = 0
        short = 0
        for order in queryset:
            with transaction.atomic():
                locked = Order.objects.select_for_update().get(pk=order.pk)
                if (
                    locked.payment_method != Order.Payment.CARD
                    or locked.payment_status == Order.PayStatus.PAID
                ):
                    skipped += 1
                    continue
                if locked.stock_released and not locked.stock_held:
                    if not rehold_stock(locked):
                        short += 1
                        skipped += 1
                        continue
                    locked.refresh_from_db()
                locked.payment_status = Order.PayStatus.PAID
                locked.paid_at = timezone.now()
                locked.payment_raw_status = "manual"
                locked.save(
                    update_fields=["payment_status", "paid_at", "payment_raw_status"]
                )
                self.log_change(request, locked, "Оплату підтверджено вручну")
                brand_mail.schedule_order_confirmation(locked.pk)
                confirmed += 1
        text = f"Підтверджено: {confirmed}, пропущено: {skipped}"
        if short:
            text = f"{text}. Немає залишку: {short}"
        self.message_user(request, text, messages.INFO)


class _ReadOnlyCatalogAdmin(GestiaModelAdmin):
    def has_module_permission(self, request):
        return False

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(NovaPoshtaWarehouse)
class NovaPoshtaWarehouseAdmin(_ReadOnlyCatalogAdmin):
    list_display = ("number", "label", "city_name", "kind", "is_active")
    list_filter = ("kind", "is_active")
    search_fields = ("number", "label", "address", "city_name", "ref")
    readonly_fields = (
        "ref",
        "number",
        "label",
        "city_ref",
        "city_name",
        "address",
        "kind",
        "is_active",
        "search_text",
    )


@admin.register(NovaPoshtaCity)
class NovaPoshtaCityAdmin(_ReadOnlyCatalogAdmin):
    list_display = ("name", "area", "ref")
    search_fields = ("name", "area", "ref")
    readonly_fields = ("ref", "name", "area", "search_text")


@admin.register(NovaPoshtaSyncState)
class NovaPoshtaSyncStateAdmin(_ReadOnlyCatalogAdmin):
    list_display = ("last_synced_at", "warehouse_count", "city_count")
    readonly_fields = ("last_synced_at", "warehouse_count", "city_count")


@admin.register(Inquiry)
class InquiryAdmin(GestiaModelAdmin):
    list_display = ("created_at", "kind", "name", "email", "phone", "sku", "product_name")
    list_filter = ("kind",)
    search_fields = ("name", "email", "phone", "sku", "product_name", "message")
    readonly_fields = ("created_at",)


@admin.register(EmailSubscriber)
class EmailSubscriberAdmin(GestiaModelAdmin):
    list_display = ("email", "source", "created_at", "promo_sent_at", "unsubscribed_at")
    list_filter = ("source",)
    search_fields = ("email",)
    readonly_fields = ("created_at", "promo_sent_at", "unsubscribed_at")
    date_hierarchy = "created_at"
