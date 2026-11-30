from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from src.catalog.catalog_total_data import COMING_SOON_LABEL
from src.catalog.models import Category, Product
from src.commerce.models import Order, OrderItem
from src.commerce.services import OrderValidationError, create_order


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

    def test_storefront_hides_price_photo_and_buy_button(self):
        page = self.client.get(self.product.get_absolute_url())
        self.assertContains(page, COMING_SOON_LABEL)
        self.assertNotContains(page, "Додати в кошик")
        self.assertNotContains(page, 'id="buy-dialog"')
        self.assertNotContains(page, "nd-pdp-gallery")
