from django.db import models

from src.content.email_defaults import BRAND_EMAIL_DEFAULTS as D
from src.content.models import SingletonModel

_MARKUP_HELP = (
    "Абзаци розділяйте порожнім рядком. **текст** — жирний. "
)
_PLACEHOLDERS = "Плейсхолдери: {number}, {collection}, {total}, {ttn}."


def _c(label, key, max_length=200, help_text=""):
    return models.CharField(label, max_length=max_length, blank=True, default=D[key], help_text=help_text)


def _t(label, key, help_text=""):
    return models.TextField(label, blank=True, default=D[key], help_text=help_text)


def _b(label, key, help_text=""):
    return models.BooleanField(label, default=D[key], help_text=help_text)


class BrandEmails(SingletonModel):
    """Тексти й теми брендованих листів клієнтам. Усе редагується в адмінці."""

    cache_key = "brand_emails_v1"

    enabled_promo = _b("Надсилати промолист", "enabled_promo")
    enabled_order = _b(
        "Надсилати лист «Замовлення прийнято»",
        "enabled_order",
        "Вимкнено — клієнт отримує старий простий лист зі сторінки «Дякуємо».",
    )
    enabled_shipped = _b("Надсилати лист «Відправлено»", "enabled_shipped")

    brand_name = _c("Назва в шапці листа", "brand_name", 60)
    brand_tagline = _c("Підпис під назвою в шапці", "brand_tagline", 80)
    footer_tagline = _c("Підпис у підвалі", "footer_tagline", 80)
    signoff = _c("Прощання", "signoff", 80)
    signoff_name = _c("Підпис бренду", "signoff_name", 80)
    unsubscribe_label = _c("Посилання «Відписатися»", "unsubscribe_label", 80)

    promo_subject = _c("Промолист: тема", "promo_subject")
    promo_eyebrow = _c("Промолист: малий напис над заголовком", "promo_eyebrow", 80)
    promo_headline = _c("Промолист: заголовок", "promo_headline")
    promo_subheadline = _c("Промолист: підзаголовок", "promo_subheadline")
    promo_body = _t("Промолист: текст", "promo_body", _MARKUP_HELP)
    promo_discount = _c("Промолист: знижка у блоці", "promo_discount", 40)
    promo_code_label = _c("Промолист: підпис над промокодом", "promo_code_label", 120)
    promo_code = _c("Промолист: промокод", "promo_code", 60)
    promo_button = _c("Промолист: кнопка", "promo_button", 120)
    promo_button_path = _c(
        "Промолист: адреса кнопки",
        "promo_button_path",
        300,
        "Адреса на сайті, наприклад /katalog/, або повне посилання https://…",
    )
    promo_quote = _t("Промолист: курсивна фраза", "promo_quote")
    promo_signoff = _c("Промолист: прощання", "promo_signoff", 80)

    order_subject = _c("Замовлення прийнято: тема", "order_subject", 200, _PLACEHOLDERS)
    order_intro = _t("Замовлення прийнято: вступ", "order_intro", _MARKUP_HELP + _PLACEHOLDERS)
    order_accepted = _c("Замовлення прийнято: жирний рядок", "order_accepted")
    order_label_number = _c("Замовлення прийнято: підпис «Номер»", "order_label_number", 60)
    order_label_collection = _c("Замовлення прийнято: підпис «Колекція»", "order_label_collection", 60)
    order_label_total = _c("Замовлення прийнято: підпис «Сума»", "order_label_total", 60)
    order_outro = _t("Замовлення прийнято: завершення", "order_outro", _MARKUP_HELP + _PLACEHOLDERS)

    ship_subject = _c("Відправлено: тема", "ship_subject", 200, _PLACEHOLDERS)
    ship_intro = _t("Відправлено: вступ", "ship_intro", _MARKUP_HELP + _PLACEHOLDERS)
    ship_status = _c("Відправлено: жирний рядок", "ship_status")
    ship_ttn_label = _c("Відправлено: підпис «Номер накладної»", "ship_ttn_label", 60)
    ship_button = _c("Відправлено: кнопка відстеження", "ship_button", 80)
    ship_outro = _t("Відправлено: завершення", "ship_outro", _MARKUP_HELP + _PLACEHOLDERS)

    unsub_title = _c("Сторінка відписки: заголовок", "unsub_title", 120)
    unsub_text = _c("Сторінка відписки: текст", "unsub_text", 300)
    unsub_button = _c("Сторінка відписки: кнопка", "unsub_button", 80)
    unsub_done_title = _c("Після відписки: заголовок", "unsub_done_title", 120)
    unsub_done_text = _c("Після відписки: текст", "unsub_done_text", 300)

    class Meta:
        verbose_name = "Листи клієнтам"
        verbose_name_plural = "Листи клієнтам"

    def __str__(self):
        return "Листи клієнтам"
