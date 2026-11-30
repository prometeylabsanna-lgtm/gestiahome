from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import translation

from src.catalog.models import Category, Product
from src.content.models import HomeCollection
from src.content.models_menu import MenuGroup, MenuGroupItem


class MenuGroupRenderTests(TestCase):
    def setUp(self):
        translation.activate("uk")
        self.boxes, _ = Category.objects.get_or_create(
            slug="svyatkovi-boksy",
            defaults={
                "name_uk": "Святкові бокси",
                "name_en": "Festive boxes",
                "is_active": True,
                "sort": 1,
            },
        )
        self.accessories, _ = Category.objects.get_or_create(
            slug="stolovi-aksesuary",
            defaults={
                "name_uk": "Столові аксесуари",
                "name_en": "Table accessories",
                "is_active": True,
                "sort": 2,
            },
        )
        self.holders, _ = Category.objects.get_or_create(
            slug="pidsvichnyky",
            defaults={
                "name_uk": "Підсвічники",
                "name_en": "Candle holders",
                "parent": self.accessories,
                "is_active": True,
                "sort": 1,
            },
        )
        self.hidden = Category.objects.create(
            name_uk="Прихована",
            name_en="Hidden",
            slug="prykhovana-menu",
            is_active=False,
            sort=9,
        )
        self.product = Product.objects.create(
            category=self.boxes,
            sku="MENU-KVITKA",
            slug="menu-kvitka-product",
            name_uk="Квітка-душа",
            price_uah=Decimal("4980"),
            price_eur=Decimal("120"),
            is_active=True,
            stock_qty=2,
        )
        self.collection = HomeCollection.objects.create(
            slug="menu-kvitka-dusha",
            title_uk="Квітка-душа",
            title_en="Soul Flower",
            category=self.boxes,
            product=self.product,
            is_active=True,
            sort=1,
        )
        self.open_group = MenuGroup.objects.create(
            title_uk="Святкові бокси",
            title_en="Festive boxes",
            sort=1,
            is_active=True,
            open_by_default=True,
        )
        self.collection_item = MenuGroupItem.objects.create(
            group=self.open_group,
            label_uk="«Квітка-душа»",
            label_en="«Soul Flower»",
            collection=self.collection,
            sort=1,
            is_active=True,
        )
        self.category_item = MenuGroupItem.objects.create(
            group=self.open_group,
            label_uk="Категорійний пункт",
            category=self.holders,
            sort=2,
            is_active=True,
        )
        self.catalog_item = MenuGroupItem.objects.create(
            group=self.open_group,
            label_uk="Підсвічники",
            sort=3,
            is_active=True,
        )

    def test_header_renders_active_groups_and_items(self):
        page = self.client.get(reverse("home"))
        self.assertEqual(page.status_code, 200)
        html = page.content.decode()
        self.assertIn("Святкові бокси", html)
        self.assertIn("Столові аксесуари", html)
        self.assertIn("«Квітка-душа»", html)
        self.assertIn("Підсвічники", html)
        self.assertNotIn("Прихована", html)
        self.assertIn('class="nd-mega__group is-open"', html)
        self.assertIn('class="nd-burger__group is-open"', html)

    def test_item_href_collection_category_catalog(self):
        self.assertEqual(
            self.collection_item.get_href(),
            reverse("collection", kwargs={"slug": "menu-kvitka-dusha"}),
        )
        self.assertEqual(self.category_item.get_href(), self.holders.get_absolute_url())
        self.assertEqual(self.catalog_item.get_href(), reverse("catalog"))
        orphan = HomeCollection.objects.create(
            title_uk="Без категорії",
            title_en="No category",
            is_active=True,
            sort=2,
        )
        item = MenuGroupItem.objects.create(
            group=self.open_group,
            label_uk="Орфан",
            collection=orphan,
            sort=3,
            is_active=True,
        )
        self.assertEqual(item.get_href(), orphan.get_absolute_url())
        self.assertEqual(
            orphan.get_absolute_url(),
            reverse("collection", kwargs={"slug": orphan.slug}),
        )

    def test_header_links_point_to_expected_urls(self):
        page = self.client.get(reverse("home"))
        html = page.content.decode()
        self.assertIn(f'href="{reverse("collection", kwargs={"slug": "menu-kvitka-dusha"})}"', html)
        self.assertIn(f'href="{self.holders.get_absolute_url()}"', html)
        self.assertIn(f'href="{reverse("catalog")}"', html)

    def test_mega_menu_shows_live_collection_cards(self):
        from src.catalog.category_nav import menu_cards

        cards = menu_cards()
        self.assertTrue(cards)
        self.assertLessEqual(len(cards), 3)
        page = self.client.get(reverse("home"))
        self.assertContains(page, "nd-mega-card")
        self.assertContains(page, cards[0].storefront_url)
        self.assertNotContains(page, "boks-rizdvyanyi-shyshky")

    def test_new_category_with_product_appears(self):
        extra = Category.objects.create(
            slug="velykodni-boksy",
            name_uk="Великодні бокси",
            is_active=True,
            sort=8,
        )
        Product.objects.create(
            category=extra,
            sku="EASTER-1",
            slug="easter-box",
            name_uk="Великодній бокс",
            price_uah=Decimal("10"),
            price_eur=Decimal("1"),
            is_active=True,
            stock_qty=1,
        )
        home = self.client.get(reverse("home"))
        catalog = self.client.get(reverse("catalog"))
        self.assertContains(home, "Великодні бокси")
        self.assertContains(catalog, "Великодні бокси")
        self.assertContains(catalog, 'value="velykodni-boksy"')
