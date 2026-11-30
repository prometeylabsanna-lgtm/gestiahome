from decimal import Decimal

from django.http import QueryDict
from django.test import TestCase

from src.catalog.models import Category, Product
from src.catalog.selectors import filter_catalog, parse_catalog_filters


class SearchSuggestTests(TestCase):
    def test_two_letters_return_matching_products(self):
        short = self.client.get("/katalog/pidkazky/?q=т")
        self.assertEqual(short.json()["items"], [])
        page = self.client.get("/katalog/pidkazky/?q=та")
        names = [item["name"] for item in page.json()["items"]]
        self.assertIn("Бокс «Тартан»", names)
        self.assertNotIn("Бокс «Квітка-душа»", names)
        tartan = next(item for item in page.json()["items"] if item["name"] == "Бокс «Тартан»")
        self.assertEqual(tartan["url"], "/kolektsiia/tartan/")
        self.assertIn("4 980", tartan["price"])


class UkrainianSearchTests(TestCase):
    def test_header_query_finds_tartan_ignoring_case(self):
        page = self.client.get("/katalog/?q=тартан")
        results = page.content.decode().split('id="catalog-results"', 1)[-1]
        self.assertIn("Бокс «Тартан»", results)
        self.assertNotIn("Бокс «Квітка-душа»", results)

        upper = self.client.get("/katalog/?q=ТАРТАН")
        upper_results = upper.content.decode().split('id="catalog-results"', 1)[-1]
        self.assertIn("Бокс «Тартан»", upper_results)


class MenuCatalogFilterTests(TestCase):
    def test_facet_uses_header_menu(self):
        page = self.client.get("/katalog/")
        self.assertContains(page, "Святкові бокси")
        self.assertContains(page, "Столові аксесуари")
        self.assertContains(page, "Підсвічники")
        self.assertContains(page, "Серветки")
        self.assertContains(page, "Кільця для серветок")
        self.assertContains(page, 'name="menu"')
        self.assertContains(page, 'value="svyatkovi-boksy"')
        self.assertContains(page, 'value="stolovi-aksesuary"')
        self.assertContains(page, 'value="servetky"')
        self.assertNotContains(page, 'name="category"')

    def test_group_and_child_filter_boxes(self):
        group = parse_catalog_filters(QueryDict("menu=svyatkovi-boksy"))
        group_skus = set(filter_catalog(Product.objects.all(), group).values_list("sku", flat=True))
        self.assertIn("COL-KVITKA", group_skus)
        self.assertIn("COL-KORINNIA", group_skus)
        self.assertNotIn("ADD-NAPKIN", group_skus)

        child = parse_catalog_filters(QueryDict("menu=kvitka-dusha"))
        child_skus = set(filter_catalog(Product.objects.all(), child).values_list("sku", flat=True))
        self.assertEqual(child_skus, {"COL-KVITKA"})

        napkins = parse_catalog_filters(QueryDict("menu=servetky"))
        napkin_skus = set(filter_catalog(Product.objects.all(), napkins).values_list("sku", flat=True))
        self.assertIn("ADD-NAPKIN", napkin_skus)
        self.assertNotIn("COL-KVITKA", napkin_skus)

    def test_addon_crumb_follows_accessory_group(self):
        page = self.client.get("/tovar/addon-llyani-servetky/")
        self.assertContains(page, "Столові аксесуари")
        self.assertContains(page, "Серветки")
        self.assertContains(page, 'href="/katalog/?menu=stolovi-aksesuary"')


class NewCategoryCatalogFilterTests(TestCase):
    def test_menu_outside_current_page_opens_full_catalog(self):
        page = self.client.get("/katalog/servetky/?menu=svyatkovi-boksy")
        self.assertEqual(page.status_code, 302)
        self.assertIn("/katalog/?", page.url)
        self.assertIn("menu=svyatkovi-boksy", page.url)
        shown = self.client.get(page.url)
        self.assertContains(shown, "Бокс")
        results = shown.content.decode().split('id="catalog-results"', 1)[-1]
        self.assertNotIn("Серветки коричневі", results)

    def test_new_category_and_search_from_napkins_page(self):
        cat = Category.objects.create(slug="nova-kategoriia", name_uk="Нова категорія", is_active=True)
        Product.objects.create(
            category=cat,
            sku="LOCK-1",
            slug="zamok-test",
            name_uk="Замок тестовий",
            price_uah=Decimal("10"),
            price_eur=Decimal("1"),
            stock_qty=1,
            is_active=True,
        )
        page = self.client.get("/katalog/servetky/?menu=nova-kategoriia")
        self.assertEqual(page.status_code, 302)
        shown = self.client.get(page.url)
        self.assertContains(shown, "Замок тестовий")
        search = self.client.get("/katalog/servetky/?q=нова-категорія")
        self.assertEqual(search.status_code, 302)
        found = self.client.get(search.url)
        self.assertContains(found, "Замок тестовий")

    def test_child_filter_stays_on_parent_category_page(self):
        page = self.client.get("/katalog/stolovi-aksesuary/?menu=servetky")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Лляні серветки")
        self.assertContains(page, 'value="servetky"')
