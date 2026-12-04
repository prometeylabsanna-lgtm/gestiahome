import base64
import json
from decimal import Decimal
from unittest.mock import MagicMock, patch

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from src.commerce.models import Order


@override_settings(PAYMENT_PROVIDER="monobank", MONOBANK_TOKEN="test")
class MonobankWebhookTests(TestCase):
    def setUp(self):
        cache.clear()
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.public_pem = self.key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        self.order = Order.objects.create(
            number="GS-MONO-1",
            source=Order.Source.CART,
            customer_name="Оля <b>",
            phone="+38067&112",
            email="olya@example.com",
            currency="uah",
            delivery_method=Order.Delivery.BRANCH,
            delivery_address="Київ",
            payment_method=Order.Payment.CARD,
            payment_status=Order.PayStatus.AWAITING,
            payment_ref="inv-mono-1",
            total=Decimal("100.00"),
            consent=True,
        )
        self.assertEqual(reverse("monobank_webhook"), "/payments/monobank/webhook/")

    def tearDown(self):
        cache.clear()

    def _body(self, **overrides) -> bytes:
        payload = {
            "invoiceId": "inv-mono-1",
            "status": "success",
            "amount": 10000,
            "ccy": 980,
            "merchantPaymInfo": {"reference": self.order.number},
        }
        payload.update(overrides)
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    def _sign(self, body: bytes, key=None) -> str:
        signer = self.key if key is None else key
        signature = signer.sign(body, ec.ECDSA(hashes.SHA256()))
        return base64.b64encode(signature).decode("ascii")

    def _post(self, body: bytes, signature: str):
        return self.client.post(
            reverse("monobank_webhook"),
            data=body,
            content_type="application/json",
            HTTP_X_SIGN=signature,
        )

    def _pubkey_response(self):
        response = MagicMock(status_code=200)
        response.json.return_value = {"key": base64.b64encode(self.public_pem).decode("ascii")}
        return response

    def _exchange(self, body: bytes, signature: str):
        with (
            patch("src.commerce.payments.monobank.requests.get", return_value=self._pubkey_response()),
            patch("src.commerce.notify.send_telegram_message", return_value=True) as send_mock,
        ):
            with self.captureOnCommitCallbacks(execute=True):
                http = self._post(body, signature)
        return http, send_mock

    def test_valid_signature_marks_paid_and_notifies_once(self):
        body = self._body()
        http, send_mock = self._exchange(body, self._sign(body))
        self.order.refresh_from_db()
        self.assertEqual(http.status_code, 200)
        self.assertEqual(self.order.payment_status, Order.PayStatus.PAID)
        self.assertIsNotNone(self.order.paid_at)
        self.assertEqual(self.order.payment_txn, "inv-mono-1")
        self.assertEqual(send_mock.call_count, 1)
        text = send_mock.call_args[0][0]
        self.assertIn("Оплата замовлення №GS-MONO-1 — Оплачено", text)
        self.assertIn("Оля &lt;b&gt;", text)
        self.assertIn("+38067&amp;112", text)
        self.assertIn("100.00", text)
        self.assertIn("uah", text)

    def test_invalid_signature_is_rejected(self):
        body = self._body()
        other = ec.generate_private_key(ec.SECP256R1())
        http, send_mock = self._exchange(body, self._sign(body, other))
        self.order.refresh_from_db()
        self.assertEqual(http.status_code, 400)
        self.assertEqual(self.order.payment_status, Order.PayStatus.AWAITING)
        self.assertEqual(self.order.payment_raw_status, "")
        self.assertIsNone(self.order.paid_at)
        self.assertEqual(send_mock.call_count, 0)

    def test_invalid_webhooks_fetch_pubkey_at_most_once(self):
        body = self._body()
        other = ec.generate_private_key(ec.SECP256R1())
        signature = self._sign(body, other)
        with patch(
            "src.commerce.payments.monobank.requests.get",
            return_value=self._pubkey_response(),
        ) as get_mock:
            first = self._post(body, signature)
            second = self._post(body, signature)
        self.assertEqual(first.status_code, 400)
        self.assertEqual(second.status_code, 400)
        self.assertLessEqual(get_mock.call_count, 1)

    def test_repeat_webhook_stays_paid_without_second_telegram(self):
        body = self._body()
        signature = self._sign(body)
        with (
            patch("src.commerce.payments.monobank.requests.get", return_value=self._pubkey_response()),
            patch("src.commerce.notify.send_telegram_message", return_value=True) as send_mock,
        ):
            with self.captureOnCommitCallbacks(execute=True):
                first = self._post(body, signature)
            self.order.refresh_from_db()
            paid_at = self.order.paid_at
            self.assertEqual(first.status_code, 200)
            self.assertEqual(self.order.payment_status, Order.PayStatus.PAID)
            self.assertEqual(send_mock.call_count, 1)
            with self.captureOnCommitCallbacks(execute=True):
                second = self._post(body, signature)
        self.order.refresh_from_db()
        self.assertEqual(second.status_code, 200)
        self.assertEqual(self.order.payment_status, Order.PayStatus.PAID)
        self.assertEqual(self.order.paid_at, paid_at)
        self.assertEqual(send_mock.call_count, 1)

    def test_amount_mismatch_does_not_change_status(self):
        body = self._body(amount=10001)
        http, send_mock = self._exchange(body, self._sign(body))
        self.order.refresh_from_db()
        self.assertEqual(http.status_code, 400)
        self.assertEqual(http.content, b"mismatch")
        self.assertEqual(self.order.payment_status, Order.PayStatus.AWAITING)
        self.assertEqual(self.order.payment_raw_status, "success")
        self.assertIsNone(self.order.paid_at)
        self.assertEqual(send_mock.call_count, 0)
