from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from src.catalog.catalog_total_data import BOXES, COMING_SOON_LABEL
from src.catalog.menu_filters import ACCESSORY_SKUS
from src.catalog.models import CatalogCell, Category, Product
from src.content.home_slots import home_popular
from src.content.models import HomeCollection
from src.content.models_menu import MenuGroupItem
from src.content.views import _home_collections


def _changes(output):
    for line in output.splitlines():
        if line.startswith("CHANGES "):
            return int(line.split()[1])
    raise AssertionError(output)


class AlignCatalogTotalTests(TestCase):
    def test_dry_run_keeps_the_database(self):
        before = Product.objects.get(sku="COL-TARTAN").price_uah
        out = StringIO()
        call_command("align_catalog_total", "--dry-run", stdout=out)
        self.assertGreater(_changes(out.getvalue()), 0)
        self.assertIn("dry-run: без запису", out.getvalue())
        self.assertEqual(Product.objects.get(sku="COL-TARTAN").price_uah, before)
        self.assertFalse(Product.objects.filter(sku="COL-BOROKKO").exists())

    def test_align_prices_order_addons_and_second_run_is_empty(self):
        dytynstvo = Product.objects.get(sku="COL-DYTYNSTVO")
        kept_en = dytynstvo.name_en
        kept_fr = dytynstvo.name_fr
        kept_title_en = HomeCollection.objects.get(slug="dytynstvo").title_en
        kept_title_fr = HomeCollection.objects.get(slug="dytynstvo").title_fr
        extra = Product.objects.create(
            category=Category.objects.get(slug="kolektsiini-dodatky"),
            sku="ZZ-EXTRA",
            slug="zz-extra",
            name_uk="Зайвий товар",
            price_uah=Decimal("10.00"),
            price_eur=Decimal("1.00"),
            stock_qty=99,
        )
        for index in range(7):
            CatalogCell.objects.create(
                product=extra,
                band=0,
                layout=CatalogCell.Layout.ROW,
                role=CatalogCell.Role.GRID,
                surface=CatalogCell.Surface.FILTERS,
                sort=index + 1,
                price_uah=Decimal("1.00"),
            )

        first = StringIO()
        call_command("align_catalog_total", stdout=first)
        self.assertGreater(_changes(first.getvalue()), 0)

        second = StringIO()
        call_command("align_catalog_total", stdout=second)
        self.assertEqual(_changes(second.getvalue()), 0)
        self.assertNotIn("UPDATED ", second.getvalue())
        self.assertNotIn("CREATED ", second.getvalue())
        self.assertNotIn("HIDDEN ", second.getvalue())

        slugs = [row.slug for row in _home_collections()]
        self.assertEqual(slugs, [box["slug"] for box in BOXES])
        prices = {
            "COL-BOROKKO": ("4999.00", "100.00"),
            "COL-STARYI-SERVIS": ("3999.00", "0.00"),
            "COL-TARTAN": ("5800.00", "120.00"),
            "COL-AROMAT-KHVOI": ("6800.00", "140.00"),
            "ADD-DIDUKH": ("850.00", "17.00"),
            "ADD-HOLDERS-EXTRA": ("1500.00", "30.00"),
            "ADD-NAPKIN": ("600.00", "13.00"),
            "ADD-HOLDERS-2": ("700.00", "15.00"),
            "ADD-RINGS": ("600.00", "0.00"),
            "ADD-NAPKIN-PLAID": ("700.00", "16.00"),
            "ADD-RINGS-GOLD": ("600.00", "13.00"),
            "ADD-HOLDERS": ("1500.00", "30.00"),
        }
        for sku, (uah, eur) in prices.items():
            product = Product.objects.get(sku=sku)
            self.assertEqual(product.price_uah, Decimal(uah), sku)
            self.assertEqual(product.price_eur, Decimal(eur), sku)
            self.assertTrue(product.is_active, sku)

        tartan = HomeCollection.objects.get(slug="tartan")
        self.assertIn("Коллекція натхненна естетикою європейського Різдва", tartan.text_uk)
        self.assertIn("The collection draws inspiration", tartan.story_en)
        self.assertEqual(tartan.box_items_uk, "")
        self.assertEqual(tartan.title_en, "Tartan")
        self.assertEqual(tartan.title_fr, "Tartan")

        staryi = HomeCollection.objects.get(slug="staryi-babusyn-servis")
        self.assertEqual(staryi.title_en, "")
        self.assertEqual(staryi.title_fr, "")
        self.assertIn("Памʼятаєте, як у дитинстві", staryi.text_uk)

        childhood = Product.objects.get(sku="COL-DYTYNSTVO")
        collection = HomeCollection.objects.get(slug="dytynstvo")
        self.assertTrue(childhood.is_coming_soon)
        self.assertEqual(childhood.name_uk, "Дитинство")
        self.assertEqual(childhood.name_en, kept_en)
        self.assertEqual(childhood.name_fr, kept_fr)
        self.assertEqual(collection.title_en, kept_title_en)
        self.assertEqual(collection.title_fr, kept_title_fr)
        self.assertEqual(collection.text_uk, COMING_SOON_LABEL)
        self.assertEqual(collection.story_fr, COMING_SOON_LABEL)
        self.assertFalse(collection.image_large)
        self.assertFalse(collection.image_small)
        self.assertTrue(childhood.card_image)
        self.assertEqual(collection.box_items_uk, "")
        through = collection.addons.through
        self.assertEqual(
            list(through.objects.filter(homecollection_id=collection.pk).values_list("product_id", flat=True)),
            [],
        )

        borokko = HomeCollection.objects.get(slug="ukrainske-borokko")
        addon_skus = list(
            borokko.addons.through.objects.filter(homecollection_id=borokko.pk)
            .order_by("id")
            .values_list("product__sku", flat=True)
        )
        self.assertEqual(addon_skus, ["ADD-DIDUKH", "ADD-HOLDERS-EXTRA", "ADD-NAPKIN"])
        self.assertEqual(Product.objects.get(sku="ADD-NAPKIN").name_en, "")
        self.assertEqual(Product.objects.get(sku="ADD-RINGS").name_fr, "")

        extra.refresh_from_db()
        self.assertFalse(extra.is_active)
        self.assertFalse(Product.objects.get(sku="COL-KVITKA").is_active)
        self.assertFalse(HomeCollection.objects.get(slug="kvitka-dusha").is_active)

        menu = list(
            MenuGroupItem.objects.filter(group__title_uk="Святкові бокси", is_active=True)
            .order_by("sort", "id")
            .values_list("collection__slug", flat=True)
        )
        self.assertEqual(menu, [box["slug"] for box in BOXES])
        self.assertEqual([product.sku for product in home_popular()], [box["sku"] for box in BOXES[:4]])

        active_cells = list(
            CatalogCell.objects.filter(surface=CatalogCell.Surface.FILTERS, is_active=True)
            .order_by("sort", "band", "id")
            .values_list("product__sku", flat=True)
        )
        self.assertEqual(active_cells, [box["sku"] for box in BOXES])
        self.assertEqual(
            CatalogCell.objects.filter(surface=CatalogCell.Surface.FILTERS, is_active=False).count(),
            2,
        )
        self.assertIn("ADD-RINGS-GOLD", ACCESSORY_SKUS["kiltsia"])

    def test_catalog_shows_five_boxes_and_childhood_cannot_be_bought(self):
        call_command("align_catalog_total", stdout=StringIO())
        page = self.client.get(reverse("catalog"))
        html = page.content.decode()
        cards = html.split('data-qa="product-card"')[1:]
        self.assertEqual(len(cards), 5)
        names = [box["name_uk"] for box in BOXES]
        for card, name in zip(cards, names):
            self.assertIn(name, card)
        media = cards[4].split("nd-card__media", 1)[1].split("</span>", 1)[0]
        self.assertNotIn("<img", media)
        self.assertIn(COMING_SOON_LABEL, cards[4])
        self.assertNotContains(page, "Квітка-душа")
        self.assertNotContains(page, "Бокс «Тартан»")

        collection = self.client.get(reverse("collection", kwargs={"slug": "dytynstvo"}))
        self.assertContains(collection, COMING_SOON_LABEL)
        self.assertNotContains(collection, "Додати в кошик")
        self.assertNotContains(collection, "dytynstvo-large")
        self.assertNotContains(collection, "dytynstvo-small")

        product = Product.objects.get(sku="COL-DYTYNSTVO")
        rejected = self.client.post(reverse("cart_add"), {"sku": product.sku, "qty": "1"})
        self.assertEqual(rejected.status_code, 422)
