"""Карткові провайдери. View викликає лише цей фасад."""

from __future__ import annotations

from django.conf import settings

from src.commerce.payments import liqpay, monobank

_CARD_CURRENCY = "uah"


def _active():
    name = str(getattr(settings, "PAYMENT_PROVIDER", "monobank") or "").strip().lower()
    if name == "liqpay":
        return liqpay
    return monobank


def card_enabled(currency: str | None = None) -> bool:
    if not _active().enabled():
        return False
    if currency is not None and str(currency).lower() != _CARD_CURRENCY:
        return False
    return True


def build_checkout(order, request) -> dict:
    return _active().build_checkout(order, request)


def ensure_payment_ref(order) -> str:
    return liqpay.ensure_payment_ref(order)


def handle_callback(data: str, signature: str) -> tuple[int, str]:
    # Колбек LiqPay лишається робочим, навіть коли нові оплати йдуть у Monobank.
    return liqpay.handle_callback(data, signature)


CHECKOUT_URL = liqpay.CHECKOUT_URL
