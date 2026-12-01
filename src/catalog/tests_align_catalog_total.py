import tempfile
from decimal import Decimal
from io import BytesIO, StringIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import translation
from PIL import Image

from src.catalog.catalog_total_data import ADDONS, BOXES, COMING_SOON_FR, COMING_SOON_LABEL
from src.core.html_sanitize import sanitize_rich_html
from src.catalog.menu_filters import ACCESSORY_SKUS
from src.catalog.models import CatalogCell, Category, Product, ProductImage
from src.commerce.cart import lines
from src.content.home_slots import home_popular
from src.content.models import HomeCollection
from src.content.models_menu import MenuGroupItem
from src.content.views import _collection_addons, _home_collections


def _png(name):
    raw = BytesIO()
    Image.new("RGB", (4, 4), (12, 34, 56)).save(raw, format="PNG")
    return SimpleUploadedFile(name, raw.getvalue(), content_type="image/png")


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
        self.assertFalse(Product.objects.filter(sku="COL-BAROKO").exists())
        self.assertFalse(Product.objects.filter(sku="COL-BOROKKO").exists())

    def test_align_prices_order_addons_and_second_run_is_empty(self):
        dytynstvo = Product.objects.get(sku="COL-DYTYNSTVO")
        kept_uah = dytynstvo.price_uah
        kept_eur = dytynstvo.price_eur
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
            "COL-BAROKO": ("4999.00", "100.00"),
            "COL-STARYI-SERVIS": ("3999.00", "80.00"),
            "COL-TARTAN": ("5800.00", "120.00"),
            "COL-AROMAT-KHVOI": ("6800.00", "140.00"),
            "ADD-DIDUKH": ("850.00", "17.00"),
            "ADD-HOLDERS-EXTRA": ("1500.00", "30.00"),
            "ADD-NAPKIN": ("600.00", "13.00"),
            "ADD-HOLDERS-2": ("700.00", "15.00"),
            "ADD-RINGS": ("600.00", "13.00"),
            "ADD-NAPKIN-PLAID": ("700.00", "16.00"),
            "ADD-RINGS-GOLD": ("600.00", "13.00"),
            "ADD-HOLDERS": ("1500.00", "30.00"),
        }
        for sku, (uah, eur) in prices.items():
            product = Product.objects.get(sku=sku)
            self.assertEqual(product.price_uah, Decimal(uah), sku)
            self.assertEqual(product.price_eur, Decimal(eur), sku)
            self.assertTrue(product.is_active, sku)

        tartan_spec = next(box for box in BOXES if box["sku"] == "COL-TARTAN")
        tartan = HomeCollection.objects.get(slug="tartan")
        self.assertEqual(tartan.text_uk, tartan_spec["text_uk"])
        self.assertIn("Колекція натхненна естетикою європейського Різдва", tartan.text_uk)
        self.assertIn("The collection draws inspiration", tartan.story_en)
        self.assertEqual(tartan.box_items_uk, tartan_spec["box_items_uk"])
        self.assertEqual(tartan.title_en, "Tartan")
        self.assertEqual(tartan.title_fr, "Tartan")
        self.assertNotIn("Collection", tartan.title_en)
        self.assertNotIn("«", tartan.title_fr)

        staryi_spec = next(box for box in BOXES if box["sku"] == "COL-STARYI-SERVIS")
        staryi = HomeCollection.objects.get(slug="staryi-babusyn-servis")
        self.assertEqual(staryi.title_en, "Grandmother’s Old Tableware")
        self.assertEqual(staryi.title_fr, "Vieux service de grand-mère")
        self.assertEqual(staryi.text_uk, staryi_spec["text_uk"])
        self.assertEqual(staryi.story_fr, sanitize_rich_html(staryi_spec["text_fr"]))
        self.assertIn("&nbsp;?", staryi.story_fr)
        self.assertNotIn("\u00a0", staryi.title_fr)
        self.assertNotIn("«", staryi.title_fr)

        box_item_expectations = (
            ("ukrainske-baroko", 7, "Ваза з покутської кераміки", "Посилання на відео майстер-класу"),
            ("aromat-khvoi", 8, "Керамічне кашпо", "Посилання на відео майстер-класу"),
            ("tartan", 12, "2 види живої хвої", "Посилання на відео майстер-класу"),
            ("staryi-babusyn-servis", 10, "2 види живої хвої", "Посилання на відео майстер-класу"),
        )
        for slug, count, first_item, last_item in box_item_expectations:
            spec = next(box for box in BOXES if box["slug"] == slug)
            row = HomeCollection.objects.get(slug=slug)
            self.assertEqual(row.box_items_uk, spec["box_items_uk"], slug)
            self.assertEqual(row.box_items_en, spec["box_items_en"], slug)
            self.assertEqual(row.box_items_fr, spec["box_items_fr"], slug)
            with translation.override("uk"):
                items = row.box_items
            self.assertEqual(len(items), count, slug)
            self.assertEqual(items[0], first_item, slug)
            self.assertEqual(items[-1], last_item, slug)

        childhood = Product.objects.get(sku="COL-DYTYNSTVO")
        collection = HomeCollection.objects.get(slug="dytynstvo")
        self.assertTrue(childhood.is_coming_soon)
        self.assertEqual(childhood.price_uah, kept_uah)
        self.assertEqual(childhood.price_eur, kept_eur)
        self.assertEqual(childhood.name_uk, "Дитинство")
        self.assertEqual(childhood.name_en, "Childhood")
        self.assertEqual(childhood.name_fr, "Enfance")
        self.assertEqual(collection.title_en, "Childhood")
        self.assertEqual(collection.title_fr, "Enfance")
        self.assertNotIn("Collection", collection.title_en)
        self.assertNotIn("«", collection.title_fr)
        self.assertEqual(collection.text_uk, COMING_SOON_LABEL)
        self.assertEqual(collection.text_en, COMING_SOON_LABEL)
        self.assertEqual(
            collection.story_fr,
            sanitize_rich_html(next(box["story_fr"] for box in BOXES if box["sku"] == "COL-DYTYNSTVO")),
        )
        self.assertIn("dytynstvo-large", collection.image_large.name)
        self.assertIn("dytynstvo-small", collection.image_small.name)
        self.assertTrue(childhood.card_image)
        self.assertEqual(collection.box_items_uk, "")
        through = collection.addons.through
        self.assertEqual(
            list(through.objects.filter(homecollection_id=collection.pk).values_list("product_id", flat=True)),
            [],
        )

        baroko = HomeCollection.objects.get(slug="ukrainske-baroko")
        self.assertEqual(baroko.product.sku, "COL-BAROKO")
        self.assertEqual(baroko.title_uk, "Українське бароко")
        self.assertEqual(baroko.title_en, "Ukrainian Baroque")
        self.assertEqual(baroko.title_fr, "Baroque ukrainien")
        self.assertIn("The Ukrainian Baroque Collection revives", baroko.text_en)
        self.assertNotIn("борокко", baroko.text_uk)
        self.assertIn("Дідух", baroko.text_uk)
        addon_skus = list(
            baroko.addons.through.objects.filter(homecollection_id=baroko.pk)
            .order_by("id")
            .values_list("product__sku", flat=True)
        )
        self.assertEqual(addon_skus, ["ADD-HOLDERS-EXTRA", "ADD-NAPKIN", "ADD-DIDUKH"])
        for spec in ADDONS:
            addon = Product.objects.get(sku=spec["sku"])
            self.assertEqual(addon.name_uk, spec["name_uk"], spec["sku"])
            self.assertEqual(addon.name_en, spec["name_en"], spec["sku"])
            self.assertEqual(addon.name_fr, spec["name_fr"], spec["sku"])
        napkin = Product.objects.get(sku="ADD-NAPKIN")
        self.assertEqual(baroko.addons.get(sku="ADD-NAPKIN").pk, napkin.pk)
        aromat = HomeCollection.objects.get(slug="aromat-khvoi")
        self.assertEqual(aromat.addons.get(sku="ADD-NAPKIN").pk, napkin.pk)
        self.assertEqual(aromat.addons.get(sku="ADD-RINGS-GOLD").name_uk, "Кільця золоті, 4 шт.")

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
        for spec in BOXES:
            named = HomeCollection.objects.get(slug=spec["slug"])
            product = named.product
            self.assertEqual(product.name_en, spec["name_en"], spec["sku"])
            self.assertEqual(product.name_fr, spec["name_fr"], spec["sku"])
            self.assertEqual(product.menu_name_en, "", spec["sku"])
            self.assertEqual(product.menu_name_fr, "", spec["sku"])
            self.assertEqual(named.seo_title_en, "")
            self.assertEqual(named.seo_title_fr, "")
            self.assertNotIn("Collection", named.title_en)
            self.assertNotIn("Collection", named.title_fr)
            item = MenuGroupItem.objects.get(
                group__title_uk="Святкові бокси",
                collection=named,
                is_active=True,
            )
            self.assertEqual(item.label_en, spec["name_en"], spec["slug"])
            self.assertEqual(item.label_fr, spec["name_fr"], spec["slug"])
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
        self.assertIn("<img", media)
        self.assertIn(COMING_SOON_LABEL, cards[4])
        self.assertNotContains(page, "Квітка-душа")
        self.assertNotContains(page, "Бокс «Тартан»")

        collection = self.client.get(reverse("collection", kwargs={"slug": "dytynstvo"}))
        self.assertContains(collection, COMING_SOON_LABEL)
        self.assertNotContains(collection, "Додати в кошик")
        self.assertContains(collection, "dytynstvo-large")
        self.assertContains(collection, "dytynstvo-small")

        product = Product.objects.get(sku="COL-DYTYNSTVO")
        rejected = self.client.post(reverse("cart_add"), {"sku": product.sku, "qty": "1"})
        self.assertEqual(rejected.status_code, 422)

        with translation.override("fr"):
            french = self.client.get(reverse("collection", kwargs={"slug": "dytynstvo"}))
        self.assertContains(french, COMING_SOON_FR)
        self.assertNotContains(french, COMING_SOON_LABEL)

    def test_renames_legacy_baroko_sku_and_slug(self):
        category = Category.objects.get(slug="kolektsiini-dodatky")
        product = Product.objects.create(
            category=category,
            sku="COL-BOROKKO",
            slug="ukrainske-borokko",
            name_uk="Українське борокко",
            price_uah=Decimal("1.00"),
            price_eur=Decimal("1.00"),
            stock_qty=99,
        )
        HomeCollection.objects.create(
            slug="ukrainske-borokko",
            title_uk="Українське борокко",
            product=product,
            sort=9,
        )
        call_command("align_catalog_total", stdout=StringIO())
        product.refresh_from_db()
        self.assertEqual(product.sku, "COL-BAROKO")
        self.assertEqual(product.slug, "ukrainske-baroko")
        self.assertEqual(product.name_uk, "Українське бароко")
        self.assertFalse(Product.objects.filter(sku="COL-BOROKKO").exists())
        self.assertFalse(HomeCollection.objects.filter(slug="ukrainske-borokko").exists())
        collection = HomeCollection.objects.get(slug="ukrainske-baroko")
        self.assertEqual(collection.product_id, product.pk)
        second = StringIO()
        call_command("align_catalog_total", stdout=second)
        self.assertEqual(_changes(second.getvalue()), 0)

    def test_cart_total_is_box_plus_separate_addon(self):
        call_command("align_catalog_total", stdout=StringIO())
        box = Product.objects.get(sku="COL-BAROKO")
        addon = Product.objects.get(sku="ADD-DIDUKH")
        added_box = self.client.post(reverse("cart_add"), {"sku": box.sku, "qty": "1"})
        added_addon = self.client.post(reverse("cart_add"), {"sku": addon.sku, "qty": "1"})
        self.assertEqual(added_box.status_code, 302)
        self.assertEqual(added_addon.status_code, 302)
        self.assertEqual(self.client.session["cart"], {box.sku: 1, addon.sku: 1})

        request = RequestFactory().get("/")
        request.session = self.client.session
        rows, total = lines(request, "uah")
        self.assertEqual([row["sku"] for row in rows], [box.sku, addon.sku])
        self.assertEqual(rows[0]["unit"], box.price_uah)
        self.assertEqual(rows[1]["unit"], addon.price_uah)
        self.assertEqual(total, box.price_uah + addon.price_uah)
        self.assertEqual(total, Decimal("5849.00"))
        _, total_eur = lines(request, "eur")
        self.assertEqual(total_eur, box.price_eur + addon.price_eur)
        self.assertEqual(total_eur, Decimal("117.00"))

        page = self.client.get(reverse("collection", kwargs={"slug": "ukrainske-baroko"}))
        self.assertContains(page, "4 999")
        self.assertContains(page, "850")
        self.assertNotContains(page, "5 849")
        self.assertContains(page, "Серветки коричневі 35 см, 4 шт.")
        self.assertNotContains(page, "входить у сет")
        self.assertNotContains(page, "включено")

    def test_baroko_addon_order_names_and_didukh_photos_survive_align(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        media = override_settings(MEDIA_ROOT=tmp.name)
        media.enable()
        self.addCleanup(media.disable)

        category = Category.objects.get(slug="kolektsiini-dodatky")
        didukh = Product.objects.create(
            category=category,
            sku="ADD-DIDUKH",
            slug="didukh-z-pshenytsi",
            name_uk="Дідух",
            price_uah=Decimal("850.00"),
            price_eur=Decimal("17.00"),
            stock_qty=99,
        )
        didukh.card_image = _png("didukh-card.png")
        didukh.save()
        gallery = ProductImage.objects.create(
            product=didukh,
            image=_png("didukh-gallery.png"),
            sort=1,
        )
        card_name = didukh.card_image.name
        gallery_name = gallery.image.name
        self.assertTrue(card_name)
        self.assertTrue(gallery_name)

        holders = Product.objects.get(sku="ADD-HOLDERS-EXTRA")
        napkin = Product.objects.get(sku="ADD-NAPKIN")
        self.assertEqual(holders.slug, "addon-pidsvichnyky-extra")
        collection = HomeCollection.objects.create(
            slug="ukrainske-baroko",
            title_uk="Українське бароко",
            sort=1,
        )
        through = collection.addons.through
        through.objects.bulk_create(
            [
                through(homecollection_id=collection.pk, product_id=product.pk)
                for product in (didukh, holders, napkin)
            ]
        )
        before = list(
            through.objects.filter(homecollection_id=collection.pk)
            .order_by("id")
            .values_list("product__sku", flat=True)
        )
        self.assertEqual(before, ["ADD-DIDUKH", "ADD-HOLDERS-EXTRA", "ADD-NAPKIN"])

        call_command("align_catalog_total", stdout=StringIO())
        expected = ["ADD-HOLDERS-EXTRA", "ADD-NAPKIN", "ADD-DIDUKH"]
        baroko = HomeCollection.objects.get(slug="ukrainske-baroko")
        order = list(
            baroko.addons.through.objects.filter(homecollection_id=baroko.pk)
            .order_by("id")
            .values_list("product__sku", flat=True)
        )
        self.assertEqual(order, expected)
        self.assertEqual([item.sku for item in _collection_addons(baroko)], expected)

        holders.refresh_from_db()
        self.assertEqual(
            holders.name_uk,
            "Набір з 2 додаткових підсвічників з покутської кераміки, 2 свічок і крученого снопа",
        )
        self.assertEqual(
            holders.name_en,
            "Set of 2 Pokuttia Ceramic Candle Holders, 2 Candles and a Twisted Sheaf",
        )
        self.assertEqual(
            holders.name_fr,
            "Lot de 2 bougeoirs en céramique de Pokouttia, 2 bougies et une gerbe torsadée",
        )
        self.assertEqual(holders.price_uah, Decimal("1500.00"))
        self.assertEqual(holders.price_eur, Decimal("30.00"))
        self.assertEqual(holders.slug, "addon-pidsvichnyky-extra")
        self.assertEqual(holders.description_uk, "")

        didukh.refresh_from_db()
        gallery.refresh_from_db()
        self.assertEqual(didukh.card_image.name, card_name)
        self.assertEqual(gallery.image.name, gallery_name)
        self.assertEqual(gallery.product_id, didukh.pk)
        self.assertEqual(ProductImage.objects.filter(product=didukh).count(), 1)

        second = StringIO()
        call_command("align_catalog_total", stdout=second)
        self.assertEqual(_changes(second.getvalue()), 0)
        self.assertNotIn("addons", second.getvalue())
        baroko = HomeCollection.objects.get(slug="ukrainske-baroko")
        order_again = list(
            baroko.addons.through.objects.filter(homecollection_id=baroko.pk)
            .order_by("id")
            .values_list("product__sku", flat=True)
        )
        self.assertEqual(order_again, expected)
        didukh.refresh_from_db()
        gallery.refresh_from_db()
        self.assertEqual(didukh.card_image.name, card_name)
        self.assertEqual(gallery.image.name, gallery_name)
