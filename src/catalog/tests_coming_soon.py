from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from src.catalog.catalog_total_data import COMING_SOON_LABEL
from src.catalog.models import Category, Product
from src.commerce.models import Order, OrderItem
from src.commerce.services import OrderValidationError, create_order
from src.core.utils import currency_labels


class ComingSoonPurchaseTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(slug="soon-cat", name_uk="Каталог")
        self.product = Product.objects.create(
            category=self.category,
            sku="SOON-1",
            slug="soon-1",
            name_uk="Ще не продається",
            price_uah=Decimal("10.00"),
            price_eur=Decimal("1.00"),
            stock_qty=99,
            is_coming_soon=True,
        )

    def test_cart_add_and_update_are_rejected(self):
        added = self.client.post(reverse("cart_add"), {"sku": self.product.sku, "qty": "1"})
        self.assertEqual(added.status_code, 422)
        self.assertNotIn(self.product.sku, self.client.session.get("cart", {}))

        session = self.client.session
        session["cart"] = {self.product.sku: 1}
        session.save()
        updated = self.client.post(reverse("cart_update"), {"sku": self.product.sku, "qty": "2"})
        self.assertEqual(updated.status_code, 422)

    def test_checkout_drops_the_line_and_order_is_rejected(self):
        session = self.client.session
        session["cart"] = {self.product.sku: 1}
        session.save()
        response = self.client.post(reverse("checkout"), {})
        self.assertRedirects(response, reverse("cart"), fetch_redirect_response=False)
        self.assertNotIn(self.product.sku, self.client.session.get("cart", {}))
        self.assertFalse(OrderItem.objects.filter(sku=self.product.sku).exists())
        with self.assertRaises(OrderValidationError):
            create_order(
                source=Order.Source.BUY_NOW,
                customer={
                    "name": "Оля",
                    "phone": "+380671112233",
                    "email": "",
                    "delivery_method": Order.Delivery.COURIER,
                    "address": "вул. Тестова 1",
                    "payment_method": Order.Payment.ON_DELIVERY,
                },
                rows=[{"sku": self.product.sku, "qty": 1, "name": self.product.name_uk}],
                currency="uah",
                language="uk",
            )

    def test_storefront_shows_photo_hides_price_and_buy_button(self):
        self.product.card_image.name = "products/cards/soon.webp"
        self.product.save(update_fields=["card_image"])
        page = self.client.get(self.product.get_absolute_url())
        price = page.content.decode().split("nd-pdp__price", 1)[1].split("</p>", 1)[0]
        self.assertContains(page, COMING_SOON_LABEL)
        self.assertContains(page, "nd-pdp-gallery")
        self.assertContains(page, "products/cards/soon.webp")
        self.assertIn(COMING_SOON_LABEL, price)
        self.assertNotIn("10", price)
        self.assertNotIn(currency_labels()[0], price)
        self.assertNotContains(page, "Додати в кошик")
        self.assertNotContains(page, 'id="buy-dialog"')
        self.assertTrue(self.product.card_photo_url.endswith("soon.webp"))
        self.assertIsNotNone(self.product.card_media)
