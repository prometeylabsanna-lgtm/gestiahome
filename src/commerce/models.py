from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from src.catalog.models import Product
from src.commerce.np_models import NovaPoshtaCity, NovaPoshtaSyncState, NovaPoshtaWarehouse

__all__ = [
    "EmailSubscriber",
    "Inquiry",
    "NovaPoshtaCity",
    "NovaPoshtaSyncState",
    "NovaPoshtaWarehouse",
    "Order",
    "OrderItem",
]


TTN_VALIDATOR = RegexValidator(r"^\d{10,20}$", "Номер накладної — від 10 до 20 цифр.")


class Order(models.Model):
    class Shipping(models.TextChoices):
        NEW = "new", "Нове"
        SHIPPED = "shipped", "Відправлено"

    class Source(models.TextChoices):
        CART = "cart", _("Кошик")
        BUY_NOW = "buy_now", _("Замовити одразу")

    class Delivery(models.TextChoices):
        BRANCH = "np_branch", _("Нова пошта — відділення")
        LOCKER = "np_locker", _("Нова пошта — поштамат")
        COURIER = "np_courier", _("Нова пошта — кур'єр")

    class Payment(models.TextChoices):
        CARD = "card", _("Онлайн карткою")
        ON_DELIVERY = "on_delivery", _("При отриманні")

    class PayStatus(models.TextChoices):
        UNPAID = "unpaid", "Не оплачено"
        AWAITING = "awaiting", "Очікує оплату"
        PAID = "paid", "Оплачено"
        FAILED = "failed", _("Помилка оплати")

    number = models.CharField("Номер", max_length=24, unique=True)
    idempotency_key = models.CharField(
        "Ключ ідемпотентності",
        max_length=64,
        null=True,
        blank=True,
        unique=True,
    )
    source = models.CharField("Джерело", max_length=16, choices=Source.choices)
    customer_name = models.CharField("Ім'я", max_length=120)
    phone = models.CharField("Телефон", max_length=32)
    email = models.EmailField("Електронна пошта", blank=True)
    language = models.CharField("Мова", max_length=8, default="uk")
    currency = models.CharField("Валюта", max_length=8, default="uah")
    delivery_method = models.CharField("Доставка", max_length=16, choices=Delivery.choices)
    delivery_address = models.CharField("Адреса", max_length=255)
    np_city_ref = models.CharField("Місто НП", max_length=64, blank=True, default="")
    np_warehouse_ref = models.CharField("Відділення НП", max_length=64, blank=True, default="")
    payment_method = models.CharField("Оплата", max_length=16, choices=Payment.choices)
    payment_status = models.CharField(
        "Стан оплати",
        max_length=16,
        choices=PayStatus.choices,
        default=PayStatus.UNPAID,
    )
    payment_ref = models.CharField(
        "Код оплати Монобанку",
        max_length=64,
        blank=True,
        default="",
        db_index=True,
    )
    payment_url = models.CharField(
        "Посилання на оплату",
        max_length=500,
        blank=True,
        default="",
    )
    payment_txn = models.CharField("Номер транзакції", max_length=64, blank=True, default="")
    payment_raw_status = models.CharField("Статус від банку", max_length=64, blank=True, default="")
    paid_at = models.DateTimeField("Оплачено о", null=True, blank=True)
    stock_held = models.BooleanField("Залишок у резерві", default=False)
    stock_released = models.BooleanField("Резерв знято", default=False)
    hold_until = models.DateTimeField("Резерв до", null=True, blank=True)
    stock_short = models.BooleanField("Оплачено без залишку", default=False)
    total = models.DecimalField("Сума", max_digits=12, decimal_places=2)
    consent = models.BooleanField("Згода", default=False)
    created_at = models.DateTimeField("Створено", auto_now_add=True)
    shipping_status = models.CharField(
        "Статус відправки",
        max_length=16,
        choices=Shipping.choices,
        default=Shipping.NEW,
    )
    ttn = models.CharField(
        "Номер накладної (ТТН)",
        max_length=20,
        blank=True,
        default="",
        validators=[TTN_VALIDATOR],
        help_text="Лише цифри. Потрібен для листа «Відправлено».",
    )
    confirm_email_sent_at = models.DateTimeField(
        "Лист «Замовлення прийнято» надіслано", null=True, blank=True
    )
    shipped_email_sent_at = models.DateTimeField(
        "Лист «Відправлено» надіслано", null=True, blank=True
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Замовлення"
        verbose_name_plural = "Замовлення"
        permissions = [
            ("confirm_payment_manually", "Підтвердити оплату вручну"),
        ]
        indexes = [
            models.Index(fields=["payment_status", "hold_until"]),
        ]

    def __str__(self):
        return self.number


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    sku = models.CharField("Артикул", max_length=64)
    name = models.CharField("Назва", max_length=200)
    qty = models.PositiveIntegerField("Кількість")
    unit_price = models.DecimalField("Ціна", max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "Позиція"
        verbose_name_plural = "Позиції"

    def __str__(self):
        return f"{self.sku} × {self.qty}"

    @property
    def line_total(self):
        return self.unit_price * self.qty


class Inquiry(models.Model):
    class Kind(models.TextChoices):
        CALLBACK = "callback", "Заявка на товар"
        CONTACT = "contact", "Зворотний зв'язок"
        WAITLIST = "waitlist", "Святкові бокси (email)"

    kind = models.CharField("Тип", max_length=16, choices=Kind.choices)
    name = models.CharField("Ім'я", max_length=120, blank=True)
    phone = models.CharField("Телефон", max_length=32, blank=True)
    email = models.EmailField("Електронна пошта", blank=True)
    message = models.TextField("Повідомлення", blank=True)
    product = models.ForeignKey(
        Product,
        verbose_name="Товар",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    product_name = models.CharField("Назва товару", max_length=200, blank=True)
    sku = models.CharField("Артикул", max_length=64, blank=True)
    consent = models.BooleanField("Згода", default=False)
    created_at = models.DateTimeField("Створено", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Заявка"
        verbose_name_plural = "Заявки"

    def __str__(self):
        return f"{self.get_kind_display()} · {self.name}"


class EmailSubscriber(models.Model):
    """Адреса, яку залишили заради знижки. Одержувач промолиста."""

    email = models.EmailField("Електронна пошта")
    source = models.CharField("Звідки", max_length=32, blank=True, default="")
    created_at = models.DateTimeField("Додано", auto_now_add=True)
    promo_sent_at = models.DateTimeField("Промолист надіслано", null=True, blank=True)
    unsubscribed_at = models.DateTimeField("Відписано", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Підписник"
        verbose_name_plural = "Підписники"
        constraints = [
            models.UniqueConstraint(Lower("email"), name="commerce_subscriber_email_lower_uniq"),
        ]

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email
