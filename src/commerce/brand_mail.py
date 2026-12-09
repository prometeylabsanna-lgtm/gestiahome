"""Брендовані листи клієнтам: промо, «Замовлення прийнято», «Відправлено».

Тексти беруться з BrandEmails (адмінка «Листи клієнтам»). Кожен лист надсилається
один раз: мітка «надіслано» ставиться до відправки і знімається, якщо SMTP відмовив.
Збій пошти ніколи не ламає оформлення чи оплату: у лог іде лише тип винятку.
"""

import logging
import re
from urllib.parse import quote

from django.conf import settings
from django.core import signing
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.html import escape
from django.utils.safestring import mark_safe

from src.content.email_defaults import BRAND_EMAIL_DEFAULTS
from src.core.utils import format_money

logger = logging.getLogger("src.commerce")

UNSUB_SALT = "gestia.email.unsubscribe"
TRACKING_URL = "https://novaposhta.ua/tracking/?cargo_number="
_PLACEHOLDER = re.compile(r"\{(number|collection|total|ttn)\}")
_BOLD = re.compile(r"\*\*(.+?)\*\*", re.S)

PALETTE = {
    "page": "#efe8de",
    "dark": "#3b2a22",
    "cream": "#faf5ef",
    "text": "#3b2a22",
    "muted": "#7a6a5e",
    "gold": "#a58d5f",
    "rule": "#cdb98f",
    "box": "#ede4d5",
    "box_border": "#c9ad7c",
    "on_dark": "#f4ebdd",
    "on_dark_soft": "#d8c8b2",
}


# ── тексти ──────────────────────────────────────────────────────────────────


def load_texts():
    from django.db.utils import OperationalError, ProgrammingError

    from src.content.models_emails import BrandEmails

    try:
        return BrandEmails.load()
    except (OperationalError, ProgrammingError):
        return None


def _text(texts, name: str) -> str:
    value = getattr(texts, name, None) if texts is not None else None
    if value is None:
        value = BRAND_EMAIL_DEFAULTS.get(name, "")
    return str(value)


def _fill(template: str, values: dict, *, escape_values: bool) -> str:
    def swap(match):
        value = str(values.get(match.group(1), ""))
        return escape(value) if escape_values else value

    return _PLACEHOLDER.sub(swap, template)


def subject_for(raw: str, values: dict, fallback: str) -> str:
    text = _fill(str(raw or "").strip() or fallback, values, escape_values=False)
    return " ".join(text.split())


def paragraphs_html(text: str, values: dict) -> list:
    result = []
    for chunk in re.split(r"\n\s*\n", str(text or "").strip()):
        chunk = chunk.strip()
        if not chunk:
            continue
        html = _fill(escape(chunk), values, escape_values=True)
        html = _BOLD.sub(r"<strong>\1</strong>", html).replace("\n", "<br>")
        result.append(mark_safe(html))
    return result


def paragraphs_plain(text: str, values: dict) -> list:
    result = []
    for chunk in re.split(r"\n\s*\n", str(text or "").strip()):
        chunk = chunk.strip()
        if chunk:
            result.append(_BOLD.sub(r"\1", _fill(chunk, values, escape_values=False)))
    return result


def inline_html(text: str, values: dict):
    return mark_safe(_fill(escape(str(text or "")), values, escape_values=True))


# ── посилання ───────────────────────────────────────────────────────────────


def absolute_url(path: str) -> str:
    raw = str(path or "").strip()
    if raw.startswith(("http://", "https://")):
        return raw
    base = str(getattr(settings, "SITE_URL", "") or "").rstrip("/")
    if not raw.startswith("/"):
        raw = "/" + raw
    return f"{base}{raw}"


def tracking_url(ttn: str) -> str:
    return TRACKING_URL + quote(str(ttn or "").strip(), safe="")


def unsubscribe_token(subscriber_id: int) -> str:
    return signing.dumps({"id": int(subscriber_id)}, salt=UNSUB_SALT)


def read_unsubscribe_token(token: str):
    try:
        data = signing.loads(str(token or ""), salt=UNSUB_SALT)
        return int(data["id"])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return None


def unsubscribe_url(subscriber_id: int) -> str:
    try:
        path = reverse("email_unsubscribe", args=[unsubscribe_token(subscriber_id)])
    except NoReverseMatch:
        return ""
    return absolute_url(path)


# ── складання листів ────────────────────────────────────────────────────────


def _shell(texts, subject: str, preheader: str) -> dict:
    return {
        "c": PALETTE,
        "subject": subject,
        "preheader": preheader,
        "brand_name": _text(texts, "brand_name"),
        "brand_tagline": _text(texts, "brand_tagline"),
        "footer_tagline": _text(texts, "footer_tagline"),
        "signoff_name": _text(texts, "signoff_name"),
    }


def order_values(order) -> dict:
    parts = []
    for item in order.items.all():
        parts.append(f"{item.name} × {item.qty}" if item.qty > 1 else item.name)
    return {
        "number": order.number,
        "collection": ", ".join(parts),
        "total": format_money(order.total, order.currency),
        "ttn": order.ttn or "",
    }


def build_promo(texts, *, unsub_url: str = ""):
    values: dict = {}
    subject = subject_for(_text(texts, "promo_subject"), values, BRAND_EMAIL_DEFAULTS["promo_subject"])
    ctx = _shell(texts, subject, _text(texts, "promo_headline"))
    body = _text(texts, "promo_body")
    ctx.update(
        {
            "eyebrow": _text(texts, "promo_eyebrow"),
            "headline": _text(texts, "promo_headline"),
            "subheadline": _text(texts, "promo_subheadline"),
            "paragraphs": paragraphs_html(body, values),
            "discount": _text(texts, "promo_discount"),
            "code_label": _text(texts, "promo_code_label"),
            "code": _text(texts, "promo_code"),
            "button": _text(texts, "promo_button"),
            "button_url": absolute_url(_text(texts, "promo_button_path") or "/"),
            "quote": _text(texts, "promo_quote"),
            "signoff": _text(texts, "promo_signoff"),
            "unsubscribe_label": _text(texts, "unsubscribe_label"),
            "unsubscribe_url": unsub_url,
        }
    )
    html = render_to_string("email/promo.html", ctx)
    lines = [ctx["headline"], ctx["subheadline"], ""]
    for text in paragraphs_plain(body, values):
        lines += [text, ""]
    if ctx["code"]:
        lines += [f"{ctx['discount']} {ctx['code_label']}: {ctx['code']}".strip(), ""]
    if ctx["button"]:
        lines += [f"{ctx['button']} {ctx['button_url']}", ""]
    if ctx["quote"]:
        lines += [ctx["quote"], ""]
    lines += [ctx["signoff"], ctx["signoff_name"]]
    if unsub_url:
        lines += ["", f"{ctx['unsubscribe_label']}: {unsub_url}"]
    return subject, html, "\n".join(lines).strip() + "\n"


def build_order(texts, order):
    values = order_values(order)
    subject = subject_for(_text(texts, "order_subject"), values, BRAND_EMAIL_DEFAULTS["order_subject"])
    ctx = _shell(texts, subject, _text(texts, "order_accepted"))
    intro = _text(texts, "order_intro")
    outro = _text(texts, "order_outro")
    rows = [
        (_text(texts, "order_label_number"), values["number"]),
        (_text(texts, "order_label_collection"), values["collection"]),
        (_text(texts, "order_label_total"), values["total"]),
    ]
    ctx.update(
        {
            "intro": paragraphs_html(intro, values),
            "accepted": inline_html(_text(texts, "order_accepted"), values),
            "rows": rows,
            "outro": paragraphs_html(outro, values),
            "signoff": _text(texts, "signoff"),
        }
    )
    html = render_to_string("email/order.html", ctx)
    lines = paragraphs_plain(intro, values)
    lines = [part for text in lines for part in (text, "")]
    accepted = _fill(_text(texts, "order_accepted"), values, escape_values=False)
    lines += [accepted, ""] if accepted else []
    lines += [f"{label} {value}".strip() for label, value in rows] + [""]
    lines += [part for text in paragraphs_plain(outro, values) for part in (text, "")]
    lines += [ctx["signoff"], ctx["signoff_name"]]
    return subject, html, "\n".join(lines).strip() + "\n"


def build_shipped(texts, order):
    values = order_values(order)
    subject = subject_for(_text(texts, "ship_subject"), values, BRAND_EMAIL_DEFAULTS["ship_subject"])
    ctx = _shell(texts, subject, _text(texts, "ship_status"))
    intro = _text(texts, "ship_intro")
    outro = _text(texts, "ship_outro")
    url = tracking_url(order.ttn)
    ctx.update(
        {
            "intro": paragraphs_html(intro, values),
            "status": inline_html(_text(texts, "ship_status"), values),
            "ttn_label": _text(texts, "ship_ttn_label"),
            "ttn": order.ttn,
            "button": _text(texts, "ship_button"),
            "button_url": url,
            "outro": paragraphs_html(outro, values),
            "signoff": _text(texts, "signoff"),
        }
    )
    html = render_to_string("email/shipped.html", ctx)
    lines = [part for text in paragraphs_plain(intro, values) for part in (text, "")]
    status = _fill(_text(texts, "ship_status"), values, escape_values=False)
    lines += [status, ""] if status else []
    lines += [f"{ctx['ttn_label']} {order.ttn}".strip()]
    if ctx["button"]:
        lines += [f"{ctx['button']}: {url}"]
    lines += [""]
    lines += [part for text in paragraphs_plain(outro, values) for part in (text, "")]
    lines += [ctx["signoff"], ctx["signoff_name"]]
    return subject, html, "\n".join(lines).strip() + "\n"


# ── відправка ───────────────────────────────────────────────────────────────


def _send(subject: str, text: str, html: str, to: str, headers=None) -> bool:
    try:
        message = EmailMultiAlternatives(
            subject=subject,
            body=text,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[to],
            headers=headers or {},
        )
        message.attach_alternative(html, "text/html")
        message.send(fail_silently=False)
        return True
    except Exception as exc:  # noqa: BLE001 — пошта не має ламати оформлення
        logger.warning("Не вдалося надіслати лист (%s)", type(exc).__name__)
        return False


def _enabled(texts, flag: str) -> bool:
    return bool(getattr(texts, flag, True)) if texts is not None else True


def _claim(model, pk, field: str, *, force: bool = False):
    """Ставить мітку «надіслано». Повертає попереднє значення або False, якщо вже надіслано."""
    row = model.objects.filter(pk=pk).values_list(field, flat=True).first()
    queryset = model.objects.filter(pk=pk)
    if not force:
        queryset = queryset.filter(**{f"{field}__isnull": True})
    if not queryset.update(**{field: timezone.now()}):
        return False
    return row if row is not None else None


def _unclaim(model, pk, field: str, previous) -> None:
    model.objects.filter(pk=pk).update(**{field: previous})


def send_order_confirmation(order_id: int) -> bool:
    from src.commerce.models import Order

    order = Order.objects.prefetch_related("items").filter(pk=order_id).first()
    if order is None or not order.email:
        return False
    texts = load_texts()
    if not _enabled(texts, "enabled_order"):
        return False
    previous = _claim(Order, order.pk, "confirm_email_sent_at")
    if previous is False:
        return False
    try:
        subject, html, text = build_order(texts, order)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Не вдалося скласти лист про замовлення (%s)", type(exc).__name__)
        _unclaim(Order, order.pk, "confirm_email_sent_at", previous)
        return False
    if _send(subject, text, html, order.email):
        return True
    _unclaim(Order, order.pk, "confirm_email_sent_at", previous)
    return False


def send_shipped_notice(order_id: int, *, force: bool = False) -> bool:
    from src.commerce.models import Order

    order = Order.objects.prefetch_related("items").filter(pk=order_id).first()
    if order is None or not order.email or not order.ttn:
        return False
    texts = load_texts()
    if not _enabled(texts, "enabled_shipped"):
        return False
    previous = _claim(Order, order.pk, "shipped_email_sent_at", force=force)
    if previous is False:
        return False
    try:
        subject, html, text = build_shipped(texts, order)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Не вдалося скласти лист про відправку (%s)", type(exc).__name__)
        _unclaim(Order, order.pk, "shipped_email_sent_at", previous)
        return False
    if _send(subject, text, html, order.email):
        return True
    _unclaim(Order, order.pk, "shipped_email_sent_at", previous)
    return False


def send_promo(subscriber_id: int) -> bool:
    from src.commerce.models import EmailSubscriber

    sub = EmailSubscriber.objects.filter(pk=subscriber_id).first()
    if sub is None or sub.unsubscribed_at is not None:
        return False
    texts = load_texts()
    if not _enabled(texts, "enabled_promo"):
        return False
    previous = _claim(EmailSubscriber, sub.pk, "promo_sent_at")
    if previous is False:
        return False
    url = unsubscribe_url(sub.pk)
    try:
        subject, html, text = build_promo(texts, unsub_url=url)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Не вдалося скласти промолист (%s)", type(exc).__name__)
        _unclaim(EmailSubscriber, sub.pk, "promo_sent_at", previous)
        return False
    headers = {}
    if url:
        headers = {
            "List-Unsubscribe": f"<{url}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        }
    if _send(subject, text, html, sub.email, headers):
        return True
    _unclaim(EmailSubscriber, sub.pk, "promo_sent_at", previous)
    return False


def _safe(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Збій листа клієнту (%s)", type(exc).__name__)
        return False


def schedule_order_confirmation(order_id: int) -> None:
    transaction.on_commit(lambda oid=order_id: _safe(send_order_confirmation, oid))


def schedule_shipped_notice(order_id: int, *, force: bool = False) -> None:
    transaction.on_commit(lambda oid=order_id: _safe(send_shipped_notice, oid, force=force))


def schedule_promo(subscriber_id: int) -> None:
    transaction.on_commit(lambda sid=subscriber_id: _safe(send_promo, sid))


# ── підписники ──────────────────────────────────────────────────────────────


def register_subscriber(email: str, source: str = ""):
    """Додає адресу (без дублікатів). Повертає (підписник, створено) або (None, False)."""
    from src.commerce.models import EmailSubscriber

    clean = str(email or "").strip().lower()
    try:
        validate_email(clean)
    except ValidationError:
        return None, False
    existing = EmailSubscriber.objects.filter(email__iexact=clean).first()
    if existing is not None:
        return existing, False
    return EmailSubscriber.objects.create(email=clean, source=source[:32]), True


def unsubscribe(subscriber_id: int) -> bool:
    from src.commerce.models import EmailSubscriber

    return bool(
        EmailSubscriber.objects.filter(pk=subscriber_id, unsubscribed_at__isnull=True).update(
            unsubscribed_at=timezone.now()
        )
    )
