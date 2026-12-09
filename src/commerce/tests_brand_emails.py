import io
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import mail, signing
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from src.commerce import brand_mail
from src.commerce.models import EmailSubscriber, Inquiry, Order, OrderItem
from src.commerce.notify import notify_order, schedule_payment_transition
from src.commerce.services import create_inquiry
from src.content.models_emails import BrandEmails

PROMO_SUBJECT = "Твоя різдвяна історія розпочалася. Твої -5% від Gestia Home"


def make_order(**extra):
    data = dict(
        number="GH-7001",
        source=Order.Source.CART,
        customer_name="Оля",
        phone="+380671112233",
        email="olya@example.com",
        currency="uah",
        delivery_method=Order.Delivery.BRANCH,
        delivery_address="Київ, відділення 1",
        payment_method=Order.Payment.ON_DELIVERY,
        total=Decimal("2490.00"),
        consent=True,
    )
    data.update(extra)
    order = Order.objects.create(**data)
    OrderItem.objects.create(order=order, sku="BOX-1", name="Колекція «Дитинство»", qty=1, unit_price=Decimal("2490"))
    return order


@override_settings(SITE_URL="https://gestia.example", ORDER_NOTIFY_EMAIL="", TELEGRAM_BOT_TOKEN="")
class OrderConfirmationTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_on_delivery_order_sends_branded_mail_once(self):
        order = make_order()
        notify_order(order.pk)
        notify_order(order.pk)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.subject, "Різдво починається з Gestia Home")
        self.assertEqual(message.to, ["olya@example.com"])
        html = message.alternatives[0][0]
        for needle in ("GH-7001", "Колекція «Дитинство»", "2 490 ₴", "Твоє замовлення прийнято!"):
            self.assertIn(needle, html)
            self.assertIn(needle, message.body)
        self.assertNotIn("{number}", html)
        order.refresh_from_db()
        self.assertIsNotNone(order.confirm_email_sent_at)

    def test_card_order_waits_for_payment(self):
        order = make_order(
            payment_method=Order.Payment.CARD, payment_status=Order.PayStatus.AWAITING
        )
        notify_order(order.pk)
        self.assertEqual(mail.outbox, [])
        order.payment_status = Order.PayStatus.PAID
        order.save(update_fields=["payment_status"])
        with self.captureOnCommitCallbacks(execute=True):
            schedule_payment_transition(Order.PayStatus.AWAITING, Order.PayStatus.PAID, order.pk)
        with self.captureOnCommitCallbacks(execute=True):
            schedule_payment_transition(Order.PayStatus.AWAITING, Order.PayStatus.PAID, order.pk)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, "Різдво починається з Gestia Home")

    def test_failed_payment_sends_no_confirmation(self):
        order = make_order(
            payment_method=Order.Payment.CARD, payment_status=Order.PayStatus.AWAITING
        )
        with self.captureOnCommitCallbacks(execute=True):
            schedule_payment_transition(Order.PayStatus.AWAITING, Order.PayStatus.FAILED, order.pk)
        self.assertEqual(mail.outbox, [])

    def test_texts_come_from_admin(self):
        texts = BrandEmails.load()
        texts.order_subject = "Дякуємо, {number}"
        texts.order_label_total = "Разом:"
        texts.save()
        order = make_order()
        self.assertTrue(brand_mail.send_order_confirmation(order.pk))
        self.assertEqual(mail.outbox[0].subject, "Дякуємо, GH-7001")
        self.assertIn("Разом:", mail.outbox[0].alternatives[0][0])

    def test_switched_off_falls_back_to_plain_mail(self):
        texts = BrandEmails.load()
        texts.enabled_order = False
        texts.save()
        order = make_order()
        notify_order(order.pk)
        self.assertEqual(len(mail.outbox), 1)
        self.assertFalse(mail.outbox[0].alternatives)
        order.refresh_from_db()
        self.assertIsNone(order.confirm_email_sent_at)

    def test_smtp_failure_does_not_raise_and_allows_retry(self):
        order = make_order()
        with patch("src.commerce.brand_mail.EmailMultiAlternatives.send", side_effect=OSError("smtp")):
            self.assertFalse(brand_mail.send_order_confirmation(order.pk))
        order.refresh_from_db()
        self.assertIsNone(order.confirm_email_sent_at)
        self.assertTrue(brand_mail.send_order_confirmation(order.pk))

    def test_html_escapes_customer_data(self):
        order = make_order()
        OrderItem.objects.filter(order=order).update(name="<script>x</script>")
        brand_mail.send_order_confirmation(order.pk)
        html = mail.outbox[0].alternatives[0][0]
        self.assertNotIn("<script>x", html)
        self.assertIn("&lt;script&gt;", html)

    def test_no_email_no_mail(self):
        order = make_order(email="")
        notify_order(order.pk)
        self.assertEqual(mail.outbox, [])


@override_settings(SITE_URL="https://gestia.example")
class ShippedNoticeTests(TestCase):
    def setUp(self):
        cache.clear()
        self.order = make_order(ttn="20451234567890", shipping_status=Order.Shipping.SHIPPED)

    def test_shipped_mail_has_ttn_and_tracking_link_once(self):
        self.assertTrue(brand_mail.send_shipped_notice(self.order.pk))
        self.assertFalse(brand_mail.send_shipped_notice(self.order.pk))
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.subject, "Твій святковий бокс уже в дорозі")
        html = message.alternatives[0][0]
        self.assertIn("20451234567890", html)
        self.assertIn("https://novaposhta.ua/tracking/?cargo_number=20451234567890", html)
        self.assertIn("Відстежити посилку", html)
        self.assertIn("https://novaposhta.ua/tracking/?cargo_number=20451234567890", message.body)

    def test_force_resends(self):
        brand_mail.send_shipped_notice(self.order.pk)
        self.assertTrue(brand_mail.send_shipped_notice(self.order.pk, force=True))
        self.assertEqual(len(mail.outbox), 2)

    def test_requires_ttn(self):
        Order.objects.filter(pk=self.order.pk).update(ttn="")
        self.assertFalse(brand_mail.send_shipped_notice(self.order.pk, force=True))
        self.assertEqual(mail.outbox, [])


@override_settings(SITE_URL="https://gestia.example")
class OrderAdminShippingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_superuser("boss", "boss@example.com", "pass-word-9")
        self.client.force_login(self.user)
        self.order = make_order()
        self.url = reverse("admin:commerce_order_change", args=[self.order.pk])

    def _form(self, **extra):
        data = {
            "customer_name": "Оля",
            "phone": "+380671112233",
            "email": "olya@example.com",
            "language": "uk",
            "currency": "uah",
            "delivery_method": Order.Delivery.BRANCH,
            "delivery_address": "Київ",
            "np_city_ref": "",
            "np_warehouse_ref": "",
            "payment_method": Order.Payment.ON_DELIVERY,
            "payment_status": Order.PayStatus.UNPAID,
            "source": Order.Source.CART,
            "shipping_status": Order.Shipping.NEW,
            "ttn": "",
            "consent": "on",
            "items-TOTAL_FORMS": "0",
            "items-INITIAL_FORMS": "0",
            "items-MIN_NUM_FORMS": "0",
            "items-MAX_NUM_FORMS": "1000",
        }
        data.update(extra)
        return data

    def _warnings(self, response):
        return [str(m) for m in response.context["messages"]] if response.context else []

    def test_shipped_with_ttn_sends_once(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                self.url,
                self._form(shipping_status=Order.Shipping.SHIPPED, ttn="20451234567890"),
                follow=True,
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.order.refresh_from_db()
        self.assertEqual(self.order.shipping_status, Order.Shipping.SHIPPED)
        self.assertIsNotNone(self.order.shipped_email_sent_at)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                self.url,
                self._form(
                    shipping_status=Order.Shipping.SHIPPED,
                    ttn="20451234567890",
                    delivery_address="Київ, 2",
                ),
                follow=True,
            )
        self.assertEqual(len(mail.outbox), 1)

    def test_shipped_without_ttn_warns_and_does_not_send(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                self.url, self._form(shipping_status=Order.Shipping.SHIPPED), follow=True
            )
        self.assertEqual(mail.outbox, [])
        self.assertTrue(any("ТТН" in text for text in self._warnings(response)))
        self.order.refresh_from_db()
        self.assertEqual(self.order.shipping_status, Order.Shipping.SHIPPED)
        self.assertIsNone(self.order.shipped_email_sent_at)

    def test_ttn_must_be_digits(self):
        response = self.client.post(
            self.url, self._form(shipping_status=Order.Shipping.SHIPPED, ttn="abc"), follow=True
        )
        self.assertEqual(mail.outbox, [])
        self.order.refresh_from_db()
        self.assertEqual(self.order.ttn, "")
        self.assertContains(response, "10 до 20 цифр")

    def test_bulk_action_sends_and_refuses_without_ttn(self):
        no_ttn = make_order(number="GH-7002", email="two@example.com")
        Order.objects.filter(pk=self.order.pk).update(ttn="20451234567890")
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse("admin:commerce_order_changelist"),
                {
                    "action": "send_shipped_notice_bulk",
                    "_selected_action": [str(self.order.pk), str(no_ttn.pk)],
                },
                follow=True,
            )
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["olya@example.com"])
        self.assertTrue(any("GH-7002" in text for text in self._warnings(response)))

    def test_bulk_action_can_resend(self):
        Order.objects.filter(pk=self.order.pk).update(ttn="20451234567890")
        for _ in range(2):
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post(
                    reverse("admin:commerce_order_changelist"),
                    {"action": "send_shipped_notice_bulk", "_selected_action": [str(self.order.pk)]},
                )
        self.assertEqual(len(mail.outbox), 2)

    def test_detail_button_action(self):
        Order.objects.filter(pk=self.order.pk).update(ttn="20451234567890")
        response = self.client.get(self.url)
        self.assertContains(response, "Надіслати сповіщення про відправку")
        detail = reverse("admin:commerce_order_send_shipped_notice_detail", args=[self.order.pk])
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.get(detail, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

    def test_mark_shipped_action_warns_without_ttn(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse("admin:commerce_order_changelist"),
                {"action": "mark_shipped", "_selected_action": [str(self.order.pk)]},
                follow=True,
            )
        self.assertEqual(mail.outbox, [])
        self.assertTrue(any("ТТН" in text for text in self._warnings(response)))


@override_settings(SITE_URL="https://gestia.example")
class PromoEmailTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_leaving_email_sends_promo_once(self):
        for _ in range(2):
            with self.captureOnCommitCallbacks(execute=True):
                create_inquiry(
                    kind=Inquiry.Kind.WAITLIST, name="", phone="", consent=True, email="Anna@Example.com"
                )
        self.assertEqual(EmailSubscriber.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.subject, PROMO_SUBJECT)
        self.assertEqual(message.to, ["anna@example.com"])
        html = message.alternatives[0][0]
        self.assertIn("iamgestia", html)
        self.assertIn("Обрати свою різдвяну колекцію →", html)
        self.assertIn("https://gestia.example/katalog/", html)
        self.assertIn("Відписатися від розсилки", html)
        self.assertIn("iamgestia", message.body)
        self.assertIn("List-Unsubscribe", message.extra_headers)
        self.assertNotIn("**", html)
        self.assertNotIn("**", message.body)

    def test_other_inquiries_do_not_subscribe(self):
        with self.captureOnCommitCallbacks(execute=True):
            create_inquiry(kind=Inquiry.Kind.CONTACT, name="Оля", phone="+380671112233", consent=True, email="a@example.com")
        self.assertEqual(EmailSubscriber.objects.count(), 0)
        self.assertEqual(mail.outbox, [])

    def test_unsubscribed_gets_nothing(self):
        sub = EmailSubscriber.objects.create(email="a@example.com")
        brand_mail.unsubscribe(sub.pk)
        self.assertFalse(brand_mail.send_promo(sub.pk))
        self.assertEqual(mail.outbox, [])

    def test_promo_texts_editable(self):
        texts = BrandEmails.load()
        texts.promo_code = "NEWCODE"
        texts.promo_subject = "Нова тема"
        texts.save()
        sub = EmailSubscriber.objects.create(email="a@example.com")
        brand_mail.send_promo(sub.pk)
        self.assertEqual(mail.outbox[0].subject, "Нова тема")
        self.assertIn("NEWCODE", mail.outbox[0].alternatives[0][0])


@override_settings(SITE_URL="https://gestia.example")
class PromoCommandTests(TestCase):
    def setUp(self):
        cache.clear()
        self.fresh = EmailSubscriber.objects.create(email="fresh@example.com")
        self.sent = EmailSubscriber.objects.create(email="sent@example.com")
        EmailSubscriber.objects.filter(pk=self.sent.pk).update(promo_sent_at="2026-12-01T10:00:00Z")
        self.out = EmailSubscriber.objects.create(email="out@example.com")
        brand_mail.unsubscribe(self.out.pk)

    def _run(self, *args):
        out = io.StringIO()
        call_command("send_promo_email", *args, "--pause", "0", stdout=out)
        return out.getvalue()

    def test_dry_run_lists_and_sends_nothing(self):
        text = self._run()
        self.assertIn("fresh@example.com", text)
        self.assertNotIn("sent@example.com", text)
        self.assertNotIn("out@example.com", text)
        self.assertEqual(mail.outbox, [])
        self.fresh.refresh_from_db()
        self.assertIsNone(self.fresh.promo_sent_at)

    def test_send_flag_sends_to_pending_only_once(self):
        self._run("--send")
        self._run("--send")
        self.assertEqual([m.to for m in mail.outbox], [["fresh@example.com"]])

    def test_limit(self):
        EmailSubscriber.objects.create(email="two@example.com")
        self._run("--send", "--limit", "1")
        self.assertEqual(len(mail.outbox), 1)

    def test_import_dry_run_then_apply(self):
        import tempfile

        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as handle:
            handle.write("email\nnew@example.com\nFRESH@example.com\nbroken\n")
            path = handle.name
        out = io.StringIO()
        call_command("import_subscribers", path, stdout=out)
        self.assertEqual(EmailSubscriber.objects.filter(email="new@example.com").count(), 0)
        call_command("import_subscribers", path, "--apply", stdout=out)
        self.assertEqual(EmailSubscriber.objects.filter(email="new@example.com").count(), 1)
        self.assertEqual(mail.outbox, [])


class UnsubscribeTests(TestCase):
    def setUp(self):
        self.sub = EmailSubscriber.objects.create(email="a@example.com")

    def test_token_round_trip_and_tamper(self):
        token = brand_mail.unsubscribe_token(self.sub.pk)
        self.assertEqual(brand_mail.read_unsubscribe_token(token), self.sub.pk)
        self.assertIsNone(brand_mail.read_unsubscribe_token(token[:-2] + "xx"))
        other = signing.dumps({"id": self.sub.pk}, salt="other-salt")
        self.assertIsNone(brand_mail.read_unsubscribe_token(other))

    def test_get_confirms_post_unsubscribes(self):
        url = reverse("email_unsubscribe", args=[brand_mail.unsubscribe_token(self.sub.pk)])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Підтвердити відписку")
        self.sub.refresh_from_db()
        self.assertIsNone(self.sub.unsubscribed_at)
        response = self.client.post(url)
        self.assertContains(response, "Ти відписана від розсилки")
        self.sub.refresh_from_db()
        self.assertIsNotNone(self.sub.unsubscribed_at)

    def test_bad_token_is_404(self):
        response = self.client.get(reverse("email_unsubscribe", args=["bad-token"]))
        self.assertEqual(response.status_code, 404)


class BrandEmailsSeedTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_singleton_is_seeded_and_editable_in_admin(self):
        texts = BrandEmails.load()
        self.assertEqual(texts.promo_subject, PROMO_SUBJECT)
        self.assertEqual(texts.promo_code, "iamgestia")
        user = User.objects.create_superuser("boss2", "b2@example.com", "pass-word-9")
        self.client.force_login(user)
        response = self.client.get(reverse("admin:content_brandemails_changelist"), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "promo_subject")


@override_settings(SITE_URL="https://gestia.example", ORDER_NOTIFY_EMAIL="", TELEGRAM_BOT_TOKEN="")
class NonUkrainianOrderTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_english_order_keeps_plain_localized_mail(self):
        order = make_order(language="en")
        notify_order(order.pk)
        self.assertEqual(len(mail.outbox), 1)
        self.assertFalse(mail.outbox[0].alternatives)
        self.assertEqual(mail.outbox[0].subject, "Order GH-7001")
