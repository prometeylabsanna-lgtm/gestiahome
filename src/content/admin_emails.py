from django.contrib import admin

from src.content.admin_thankyou import _OpenSingleton
from src.content.models_emails import BrandEmails


@admin.register(BrandEmails)
class BrandEmailsAdmin(_OpenSingleton):
    fieldsets = (
        ("Вмикачі", {"fields": ("enabled_promo", "enabled_order", "enabled_shipped")}),
        (
            "Шапка, підвал і підпис",
            {
                "fields": (
                    "brand_name",
                    "brand_tagline",
                    "footer_tagline",
                    "signoff",
                    "signoff_name",
                    "unsubscribe_label",
                )
            },
        ),
        (
            "Промолист (знижка −5%)",
            {
                "fields": (
                    "promo_subject",
                    "promo_eyebrow",
                    "promo_headline",
                    "promo_subheadline",
                    "promo_body",
                    "promo_discount",
                    "promo_code_label",
                    "promo_code",
                    "promo_button",
                    "promo_button_path",
                    "promo_quote",
                    "promo_signoff",
                )
            },
        ),
        (
            "Лист «Замовлення прийнято»",
            {
                "fields": (
                    "order_subject",
                    "order_intro",
                    "order_accepted",
                    "order_label_number",
                    "order_label_collection",
                    "order_label_total",
                    "order_outro",
                )
            },
        ),
        (
            "Лист «Відправлено Новою поштою»",
            {
                "fields": (
                    "ship_subject",
                    "ship_intro",
                    "ship_status",
                    "ship_ttn_label",
                    "ship_button",
                    "ship_outro",
                )
            },
        ),
        (
            "Сторінка відписки",
            {
                "fields": (
                    "unsub_title",
                    "unsub_text",
                    "unsub_button",
                    "unsub_done_title",
                    "unsub_done_text",
                )
            },
        ),
    )
