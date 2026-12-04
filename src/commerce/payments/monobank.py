"""Monobank еквайринг: інвойс і вебхук X-Sign. Суми лише з замовлення в БД."""

from __future__ import annotations

import base64
import binascii
import json
import logging
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urlencode, urlsplit

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from src.commerce.models import Order
from src.commerce.stock_hold import rehold_stock, release_held_stock

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT = 10
_PUBKEY_CACHE_KEY = "monobank:merchant:pubkey"
_PUBKEY_REFETCH_KEY = "monobank:merchant:pubkey:refetch"
_PUBKEY_TTL = 24 * 60 * 60
_PUBKEY_REFETCH_TTL = 300
_CARD_CURRENCY = "uah"
_PAGE_HOSTS = frozenset({"pay.monobank.ua", "pay.mbnk.biz"})
_PAID = frozenset({"success"})
_FAILED = frozenset({"failure", "expired", "reversed"})


class InvoiceError(Exception):
    """Банк або мережа не віддали інвойс. Назовні не прокидаємо."""


def enabled() -> bool:
    return bool(getattr(settings, "MONOBANK_TOKEN", ""))


def _kopiyky(value) -> int:
    amount = Decimal(str(value)) * Decimal("100")
    return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _absolute(path: str, request) -> str:
    base = str(getattr(settings, "SITE_URL", "") or "").strip().rstrip("/")
    if base:
        return f"{base}{path}"
    if request is not None:
        return request.build_absolute_uri(path)
    return path


def _valid_page_url(url: str) -> bool:
    parts = urlsplit(str(url or "").strip())
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and host in _PAGE_HOSTS and parts.username is None


def _tax_ids() -> list[int] | None:
    raw = str(getattr(settings, "MONOBANK_BASKET_TAX_IDS", "") or "").strip()
    if not raw:
        return None
    ids: list[int] = []
    for part in raw.split(","):
        piece = part.strip()
        if not piece:
            continue
        try:
            ids.append(int(piece))
        except ValueError:
            continue
    return ids or None


def _basket(items) -> list[dict]:
    tax = _tax_ids()
    rows = []
    for item in items:
        unit = _kopiyky(item.unit_price)
        qty = int(item.qty)
        row = {
            "name": str(item.name or item.sku)[:200],
            "qty": qty,
            "sum": unit,
            "total": unit * qty,
            "code": str(item.sku)[:64],
            "unit": "шт.",
        }
        if tax:
            row["tax"] = tax
        rows.append(row)
    return rows


def _invoice_body(order: Order, items, request) -> dict:
    thanks = f"{reverse('thanks')}?{urlencode({'kind': 'order', 'number': order.number})}"
    return {
        "amount": _kopiyky(order.total),
        "ccy": 980,
        "merchantPaymInfo": {
            "reference": order.number,
            "destination": f"Gestia — замовлення №{order.number}",
            "basketOrder": _basket(items),
        },
        "redirectUrl": _absolute(thanks, request),
        "webHookUrl": _absolute(reverse("monobank_webhook"), request),
        "validity": int(settings.MONOBANK_INVOICE_VALIDITY),
        "paymentType": "debit",
    }


def _create_invoice(body: dict) -> dict:
    url = f"{str(settings.MONOBANK_API_BASE).rstrip('/')}/api/merchant/invoice/create"
    try:
        response = requests.post(
            url,
            json=body,
            headers={"X-Token": settings.MONOBANK_TOKEN},
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("monobank не створив інвойс (%s)", type(exc).__name__)
        raise InvoiceError from None
    if not isinstance(data, dict):
        logger.warning("monobank інвойс: несподівана відповідь")
        raise InvoiceError
    invoice_id = str(data.get("invoiceId") or "").strip()
    page_url = str(data.get("pageUrl") or "").strip()
    if not invoice_id or not page_url or len(invoice_id) > 64 or len(page_url) > 500:
        logger.warning("monobank інвойс без ідентифікатора або посилання")
        raise InvoiceError
    if not _valid_page_url(page_url):
        logger.warning("monobank інвойс: посилання не з платіжного домену")
        raise InvoiceError
    return {"invoiceId": invoice_id, "pageUrl": page_url}


def _sync(order: Order, locked: Order) -> None:
    order.payment_ref = locked.payment_ref
    order.payment_url = locked.payment_url
    order.payment_status = locked.payment_status
    order.payment_raw_status = locked.payment_raw_status
    order.payment_txn = locked.payment_txn
    order.paid_at = locked.paid_at


def _ensure_invoice(order: Order, request) -> dict:
    with transaction.atomic():
        locked = Order.objects.select_for_update().get(pk=order.pk)
        if locked.payment_status == Order.PayStatus.PAID:
            _sync(order, locked)
            return {"order": order}
        page = locked.payment_url if _valid_page_url(locked.payment_url) else ""
        if locked.payment_status == Order.PayStatus.AWAITING and locked.payment_ref and page:
            _sync(order, locked)
            return {"redirect_url": page, "order": order}
        if locked.payment_status == Order.PayStatus.FAILED:
            if locked.stock_released and not locked.stock_held:
                if not rehold_stock(locked):
                    _sync(order, locked)
                    return {"stock_blocked": True, "order": order}
                locked.refresh_from_db()
        items = list(locked.items.order_by("pk"))
        created = _create_invoice(_invoice_body(locked, items, request))
        locked.payment_ref = created["invoiceId"]
        locked.payment_url = created["pageUrl"]
        locked.payment_status = Order.PayStatus.AWAITING
        locked.payment_raw_status = ""
        locked.save(
            update_fields=["payment_ref", "payment_url", "payment_status", "payment_raw_status"]
        )
        _sync(order, locked)
        logger.info("monobank інвойс order=%s", locked.number)
        return {"redirect_url": locked.payment_url, "order": order}


def build_checkout(order: Order, request) -> dict:
    """Повертає redirect_url або ознаку помилки. Виняток банку не виходить назовні."""
    if str(order.currency or "").lower() != _CARD_CURRENCY:
        raise ValueError("Monobank підтримує лише гривню")
    if not enabled():
        return {"pay_unavailable": True, "order": order}
    try:
        return _ensure_invoice(order, request)
    except InvoiceError:
        order.refresh_from_db()
        return {"pay_unavailable": True, "order": order}


def _b64(value: str) -> bytes | None:
    compact = "".join(str(value or "").split())
    if not compact:
        return None
    pad = (-len(compact)) % 4
    try:
        return base64.b64decode(compact + ("=" * pad), validate=False)
    except (ValueError, binascii.Error):
        return None


def _pem_from_key_field(raw: str) -> bytes | None:
    text = str(raw or "").strip()
    if "BEGIN PUBLIC KEY" in text or "BEGIN EC" in text:
        return text.encode("utf-8")
    decoded = _b64(text)
    if not decoded:
        return None
    if b"BEGIN PUBLIC KEY" in decoded or b"BEGIN EC" in decoded:
        return decoded
    return None


def _fetch_pubkey() -> bytes | None:
    url = f"{str(settings.MONOBANK_API_BASE).rstrip('/')}/api/merchant/pubkey"
    try:
        response = requests.get(
            url,
            headers={"X-Token": settings.MONOBANK_TOKEN},
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("monobank pubkey недоступний (%s)", type(exc).__name__)
        return None
    if not isinstance(data, dict):
        return None
    pem = _pem_from_key_field(str(data.get("key") or ""))
    if not pem:
        logger.warning("monobank pubkey відповідь без ключа")
        return None
    cache.set(_PUBKEY_CACHE_KEY, pem, _PUBKEY_TTL)
    return pem


def _verify(body: bytes, signature_b64: str, pem: bytes) -> bool:
    signature = _b64(signature_b64)
    if not signature or not pem:
        return False
    try:
        key = serialization.load_pem_public_key(pem)
        key.verify(signature, body, ec.ECDSA(hashes.SHA256()))
    except Exception as exc:
        logger.info("monobank підпис не збігся (%s)", type(exc).__name__)
        return False
    return True


def _signature_ok(body: bytes, x_sign: str) -> bool:
    cached = cache.get(_PUBKEY_CACHE_KEY)
    pem = bytes(cached) if isinstance(cached, (bytes, bytearray)) else None
    if pem and _verify(body, x_sign, pem):
        return True
    if pem is not None and not cache.add(_PUBKEY_REFETCH_KEY, 1, _PUBKEY_REFETCH_TTL):
        return False
    if pem is None:
        cache.add(_PUBKEY_REFETCH_KEY, 1, _PUBKEY_REFETCH_TTL)
    fresh = _fetch_pubkey()
    if not fresh:
        return False
    if pem is not None and fresh == pem:
        return False
    return _verify(body, x_sign, fresh)


def _as_int(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not value.is_integer():
            return None
        return int(value)
    text = str(value).strip()
    if not text or not text.lstrip("-").isdigit():
        return None
    return int(text)


def _reference(payload: dict) -> str:
    info = payload.get("merchantPaymInfo")
    if isinstance(info, dict):
        nested = str(info.get("reference") or "").strip()
        if nested:
            return nested
    return str(payload.get("reference") or "").strip()


def _txn(payload: dict, invoice_id: str) -> str:
    info = payload.get("paymentInfo")
    if isinstance(info, dict):
        for key in ("tranId", "rrn"):
            value = str(info.get(key) or "").strip()
            if value:
                return value[:64]
    return invoice_id[:64]


def _lock_one(**filters) -> Order | None:
    rows = list(Order.objects.select_for_update().filter(**filters).order_by("pk")[:2])
    if len(rows) > 1:
        raise LookupError
    return rows[0] if rows else None


def _current_invoice(order: Order, invoice_id: str) -> bool:
    if not invoice_id:
        return True
    current = order.payment_ref or ""
    if not current:
        return True
    return invoice_id == current


def _remember(order: Order, status: str) -> None:
    order.payment_raw_status = status
    order.save(update_fields=["payment_raw_status"])


def _schedule(previous: str, order: Order) -> None:
    from src.commerce.notify import schedule_payment_transition

    schedule_payment_transition(previous, order.payment_status, order.pk)


def _apply(order: Order, payload: dict, invoice_id: str, status: str) -> None:
    previous = order.payment_status
    txn = _txn(payload, invoice_id)
    if order.payment_status == Order.PayStatus.PAID:
        if status in _FAILED:
            logger.warning("monobank %s після оплати проігноровано order=%s", status, order.number)
        if status and _current_invoice(order, invoice_id) and order.payment_raw_status != status:
            _remember(order, status)
        return
    if status in _PAID:
        order.payment_status = Order.PayStatus.PAID
        order.paid_at = timezone.now()
        order.payment_raw_status = status
        order.payment_txn = txn
        order.save(
            update_fields=["payment_status", "paid_at", "payment_raw_status", "payment_txn"]
        )
        _schedule(previous, order)
        logger.info("monobank оплачено order=%s", order.number)
        return
    if status in _FAILED:
        if invoice_id and invoice_id == (order.payment_ref or ""):
            order.payment_status = Order.PayStatus.FAILED
            order.payment_raw_status = status
            fields = ["payment_status", "payment_raw_status"]
            if txn:
                order.payment_txn = txn
                fields.append("payment_txn")
            release_held_stock(order)
            order.save(update_fields=fields)
            _schedule(previous, order)
            logger.info("monobank помилка оплати order=%s", order.number)
        return
    if status and _current_invoice(order, invoice_id) and order.payment_raw_status != status:
        _remember(order, status)


def handle_webhook(raw_body: bytes, x_sign: str) -> tuple[int, str]:
    """X-Sign перевіряється до будь-якої зміни замовлення. X-Token запиту не читається."""
    if isinstance(raw_body, str):
        raw_body = raw_body.encode("utf-8")
    body = bytes(raw_body or b"")
    signature = str(x_sign or "").strip()
    if not body or len(body) > 65536 or not signature or len(signature) > 512:
        return 400, "bad request"
    if not enabled():
        return 503, "disabled"
    if not _signature_ok(body, signature):
        logger.info("monobank webhook відхилено: підпис")
        return 400, "bad signature"
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return 400, "bad data"
    if not isinstance(payload, dict):
        return 400, "bad data"

    reference = _reference(payload)
    invoice_id = str(payload.get("invoiceId") or "").strip()
    status = str(payload.get("status") or "").strip().lower()[:64]
    with transaction.atomic():
        try:
            by_ref = _lock_one(number=reference) if reference else None
            by_invoice = _lock_one(payment_ref=invoice_id) if invoice_id else None
        except LookupError:
            logger.warning("monobank invoiceId не однозначний")
            return 400, "mismatch"
        if by_ref is not None and by_invoice is not None and by_ref.pk != by_invoice.pk:
            logger.warning("monobank reference і invoiceId вказують на різні замовлення")
            return 400, "mismatch"
        order = by_ref or by_invoice
        if order is None:
            return 404, "not found"
        if order.payment_method != Order.Payment.CARD:
            return 400, "not card"
        amount = _as_int(payload.get("amount"))
        ccy = _as_int(payload.get("ccy"))
        if amount is None or ccy is None:
            return 400, "bad amount"
        order_uah = str(order.currency or "").lower() == _CARD_CURRENCY
        if amount != _kopiyky(order.total) or ccy != 980 or not order_uah:
            if status:
                order.payment_raw_status = status
                order.save(update_fields=["payment_raw_status"])
            logger.warning("monobank розбіжність суми order=%s", order.number)
            return 400, "mismatch"
        _apply(order, payload, invoice_id, status)
    return 200, "OK"
