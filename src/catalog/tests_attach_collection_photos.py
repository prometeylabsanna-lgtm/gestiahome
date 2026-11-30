import tempfile
from decimal import Decimal
from io import BytesIO, StringIO
from pathlib import Path

from django.core.files.storage import default_storage
from django.core.management import call_command
from django.test import TestCase, override_settings
from PIL import Image

from src.catalog.models import CatalogCell, Category, Product, ProductImage
from src.content.models import HomeCollection, HomeCollectionImage

PREFIX = "gestia/2026-11-30"


def _changes(output: str) -> int:
    for line in output.splitlines():
        if line.startswith("CHANGES "):
            return int(line.split()[1])
    raise AssertionError(output)


def _webp(color: tuple[int, int, int]) -> bytes:
    buffer = BytesIO()
    image = Image.new("RGB", (2, 2), color)
    try:
        image.save(buffer, format="WEBP")
    finally:
        image.close()
    return buffer.getvalue()


class AttachCollectionPhotosTests(TestCase):
    def setUp(self):
        self.media_dir = tempfile.TemporaryDirectory()
        self.src_dir = tempfile.TemporaryDirectory()
        self.media = override_settings(MEDIA_ROOT=self.media_dir.name)
        self.media.enable()
        self.addCleanup(self.media.disable)
        self.addCleanup(self.media_dir.cleanup)
        self.addCleanup(self.src_dir.cleanup)
        self.assertEqual(
            Path(default_storage.location).resolve(),
            Path(self.media_dir.name).resolve(),
        )

    def _write(self, filename: str, color: tuple[int, int, int]) -> bytes:
        payload = _webp(color)
        (Path(self.src_dir.name) / filename).write_bytes(payload)
        return payload

    def _call(self, *args):
        out, err = StringIO(), StringIO()
        call_command(
            "attach_collection_photos",
            "--src",
            self.src_dir.name,
            *args,
            stdout=out,
            stderr=err,
        )
        return out.getvalue(), err.getvalue()

    def test_tartan_fields_second_run_and_missing_sources(self):
        category = Category.objects.order_by("pk").first()
        if category is None:
            category = Category.objects.create(slug="attach-photos", name_uk="Каталог")
        product, _created = Product.objects.get_or_create(
            sku="COL-TARTAN",
            defaults={
                "category": category,
                "slug": "col-tartan",
                "name_uk": "Тартан",
                "price_uah": Decimal("5800.00"),
                "price_eur": Decimal("120.00"),
                "stock_qty": 99,
            },
        )
        collection, _created = HomeCollection.objects.get_or_create(
            slug="tartan",
            defaults={"title_uk": "Тартан"},
        )
        collection.image_large.name = "home/collections/old-large.webp"
        collection.image_small.name = "home/collections/old-small.webp"
        collection.alt_large_uk = "Залишити"
        collection.alt_small_uk = ""
        collection.save(update_fields=["image_large", "image_small", "alt_large_uk", "alt_small_uk"])
        product.card_image.name = "products/cards/old.webp"
        product.save(update_fields=["card_image"])
        cell = CatalogCell.objects.create(
            product=product,
            band=0,
            layout=CatalogCell.Layout.ROW,
            role=CatalogCell.Role.GRID,
            surface=CatalogCell.Surface.FILTERS,
            sort=1,
            price_uah=Decimal("1.00"),
        )
        other = Product.objects.create(
            category=product.category,
            sku="ZZ-ATTACH",
            slug="zz-attach",
            name_uk="Інший",
            price_uah=Decimal("10.00"),
            price_eur=Decimal("1.00"),
            stock_qty=1,
        )
        other_cell = CatalogCell.objects.create(
            product=other,
            band=0,
            layout=CatalogCell.Layout.ROW,
            role=CatalogCell.Role.GRID,
            surface=CatalogCell.Surface.FILTERS,
            sort=2,
            price_uah=Decimal("1.00"),
        )
        foreign = HomeCollectionImage(collection=collection, sort=50, alt_uk="чуже")
        foreign.image.name = "home/collections/gallery/foreign.webp"
        foreign.save()
        payloads = {
            "gestia_14.webp": self._write("gestia_14.webp", (14, 1, 1)),
            "gestia_14_card.webp": self._write("gestia_14_card.webp", (14, 2, 2)),
            "gestia_13_card.webp": self._write("gestia_13_card.webp", (13, 3, 3)),
            "gestia_23.webp": self._write("gestia_23.webp", (23, 4, 4)),
            "gestia_24.webp": self._write("gestia_24.webp", (24, 5, 5)),
            "gestia_15.webp": self._write("gestia_15.webp", (1, 2, 3)),
            "gestia_16.webp": self._write("gestia_16.webp", (7, 8, 9)),
            "gestia_28.webp": self._write("gestia_28.webp", (28, 1, 1)),
            "gestia_29.webp": self._write("gestia_29.webp", (29, 2, 2)),
            "gestia_30.webp": self._write("gestia_30.webp", (30, 3, 3)),
            "gestia_31.webp": self._write("gestia_31.webp", (31, 4, 4)),
        }
        childhood = HomeCollection.objects.filter(slug="dytynstvo").first()
        childhood_large = childhood.image_large.name if childhood else None
        childhood_small = childhood.image_small.name if childhood else None
        collections_before = set(HomeCollection.objects.values_list("pk", flat=True))
        products_before = set(Product.objects.values_list("pk", flat=True))
        gallery_before = set(HomeCollectionImage.objects.values_list("pk", flat=True))
        cells_before = set(CatalogCell.objects.values_list("pk", flat=True))

        dry_out, dry_err = self._call("--dry-run")
        dry_lines = [line for line in dry_out.splitlines() if line.startswith(("COPIED ", "UPDATED "))]
        self.assertGreater(_changes(dry_out), 0)
        self.assertEqual(_changes(dry_out), len(dry_lines))
        self.assertIn("WARNING", dry_err)
        self.assertFalse((Path(self.media_dir.name) / "gestia").exists())
        collection.refresh_from_db()
        product.refresh_from_db()
        cell.refresh_from_db()
        self.assertEqual(collection.image_large.name, "home/collections/old-large.webp")
        self.assertEqual(product.card_image.name, "products/cards/old.webp")
        self.assertEqual(cell.image.name, "")

        out, err = self._call()
        lines = [line for line in out.splitlines() if line.startswith(("COPIED ", "UPDATED "))]
        self.assertEqual(_changes(out), len(lines))
        self.assertGreater(_changes(out), 0)
        self.assertIn("WARNING", err)
        self.assertIn("gestia_01.webp", err)
        self.assertIn("gestia_08.webp", err)
        self.assertIn("gestia_17.webp", err)
        self.assertNotIn("gestia_13.webp", err)
        self.assertNotIn("dytynstvo", err)

        collection.refresh_from_db()
        product.refresh_from_db()
        cell.refresh_from_db()
        other_cell.refresh_from_db()
        foreign.refresh_from_db()
        self.assertEqual(collection.image_large.name, f"{PREFIX}/gestia_14.webp")
        self.assertEqual(collection.image_small.name, f"{PREFIX}/gestia_13_card.webp")
        self.assertEqual(collection.alt_large_uk, "Залишити")
        self.assertEqual(collection.alt_small_uk, collection.title_uk)
        self.assertEqual(product.card_image.name, f"{PREFIX}/gestia_14_card.webp")
        self.assertEqual(product.cover.image.name, f"{PREFIX}/gestia_14_card.webp")
        self.assertEqual(
            ProductImage.objects.filter(product=product, image=f"{PREFIX}/gestia_14_card.webp").count(),
            1,
        )
        self.assertEqual(collection.product_id, product.pk)
        linked = HomeCollectionImage.objects.filter(collection=collection, image__startswith=f"{PREFIX}/")
        self.assertGreater(linked.count(), 0)
        self.assertEqual(set(linked.values_list("product_id", flat=True)), {product.pk})
        self.assertFalse(foreign.product_id)
        self.assertEqual(
            set(CatalogCell.objects.filter(product=product).values_list("image", flat=True)),
            {f"{PREFIX}/gestia_14_card.webp"},
        )
        self.assertEqual(cell.image.name, f"{PREFIX}/gestia_14_card.webp")
        self.assertEqual(
            [photo["url"].rsplit("/", 1)[-1] for photo in collection.gallery_photos()][:10],
            [
                "gestia_14.webp",
                "gestia_13_card.webp",
                "gestia_23.webp",
                "gestia_24.webp",
                "gestia_15.webp",
                "gestia_16.webp",
                "gestia_28.webp",
                "gestia_29.webp",
                "gestia_30.webp",
                "gestia_31.webp",
            ],
        )
        self.assertEqual(other_cell.image.name, "")
        self.assertEqual(foreign.image.name, "home/collections/gallery/foreign.webp")
        self.assertEqual(foreign.sort, 50)
        self.assertEqual(foreign.alt_uk, "чуже")
        media = Path(self.media_dir.name)
        for filename in payloads:
            self.assertEqual((media / PREFIX / filename).read_bytes(), payloads[filename])
        if childhood is not None:
            childhood.refresh_from_db()
            self.assertEqual(childhood.image_large.name, childhood_large)
            self.assertEqual(childhood.image_small.name, childhood_small)
        self.assertEqual(set(HomeCollection.objects.values_list("pk", flat=True)), collections_before)
        self.assertEqual(set(Product.objects.values_list("pk", flat=True)), products_before)
        gallery_after = set(HomeCollectionImage.objects.values_list("pk", flat=True))
        self.assertTrue(gallery_before <= gallery_after)
        self.assertEqual(len(gallery_after - gallery_before), 8)
        self.assertEqual(set(CatalogCell.objects.values_list("pk", flat=True)), cells_before)

        stamp = (media / PREFIX / "gestia_15.webp").stat().st_mtime_ns
        again, again_err = self._call()
        self.assertEqual(_changes(again), 0)
        self.assertNotIn("UPDATED ", again)
        self.assertNotIn("COPIED ", again)
        self.assertEqual(
            ProductImage.objects.filter(product=product, image=f"{PREFIX}/gestia_14_card.webp").count(),
            1,
        )
        self.assertIn("WARNING", again_err)
        self.assertEqual((media / PREFIX / "gestia_15.webp").stat().st_mtime_ns, stamp)
        self.assertEqual((media / PREFIX / "gestia_15.webp").read_bytes(), payloads["gestia_15.webp"])

    def test_dytynstvo_slots_gallery_and_second_run(self):
        category = Category.objects.order_by("pk").first()
        if category is None:
            category = Category.objects.create(slug="attach-dytynstvo", name_uk="Каталог")
        product, _created = Product.objects.get_or_create(
            sku="COL-DYTYNSTVO",
            defaults={
                "category": category,
                "slug": "col-dytynstvo",
                "name_uk": "Дитинство",
                "price_uah": Decimal("1.00"),
                "price_eur": Decimal("1.00"),
                "stock_qty": 1,
            },
        )
        product.is_coming_soon = True
        product.save(update_fields=["is_coming_soon"])
        collection, _created = HomeCollection.objects.get_or_create(
            slug="dytynstvo",
            defaults={"title_uk": "Дитинство", "product": product},
        )
        if collection.product_id != product.pk:
            collection.product = product
            collection.save(update_fields=["product"])
        self._write("gestia_27.webp", (27, 1, 1))
        self._write("gestia_27_card.webp", (27, 2, 2))
        self._write("gestia_26_card.webp", (26, 3, 3))
        self._write("gestia_25.webp", (25, 4, 4))

        out, err = self._call()
        self.assertGreater(_changes(out), 0)
        self.assertNotIn("gestia_27.webp", err)
        self.assertNotIn("gestia_26.webp", err)
        self.assertNotIn("gestia_25.webp", err)

        collection.refresh_from_db()
        product.refresh_from_db()
        self.assertEqual(collection.image_large.name, f"{PREFIX}/gestia_27.webp")
        self.assertEqual(collection.image_small.name, f"{PREFIX}/gestia_26_card.webp")
        self.assertEqual(product.card_image.name, f"{PREFIX}/gestia_27_card.webp")
        self.assertEqual(product.cover.image.name, f"{PREFIX}/gestia_27_card.webp")
        self.assertEqual(
            set(HomeCollectionImage.objects.filter(collection=collection).values_list("product_id", flat=True)),
            {product.pk},
        )
        self.assertEqual(
            [photo["url"].rsplit("/", 1)[-1] for photo in collection.gallery_photos()],
            ["gestia_27.webp", "gestia_26_card.webp", "gestia_25.webp"],
        )

        again, _err = self._call()
        self.assertEqual(_changes(again), 0)

    def test_gallery_sort_and_different_bytes_rewrite_one_file(self):
        category = Category.objects.order_by("pk").first()
        if category is None:
            category = Category.objects.create(slug="attach-aromat", name_uk="Каталог")
        product, _created = Product.objects.get_or_create(
            sku="COL-AROMAT-KHVOI",
            defaults={
                "category": category,
                "slug": "col-aromat-khvoi",
                "name_uk": "Аромат хвої",
                "price_uah": Decimal("6800.00"),
                "price_eur": Decimal("140.00"),
                "stock_qty": 4,
            },
        )
        collection, _created = HomeCollection.objects.get_or_create(
            slug="aromat-khvoi",
            defaults={"title_uk": "Аромат хвої"},
        )
        if not collection.title_uk:
            collection.title_uk = "Аромат хвої"
            collection.save(update_fields=["title_uk"])
        if collection.product_id != product.pk:
            collection.product = product
            collection.save(update_fields=["product"])
        collection.alt_large_uk = ""
        collection.alt_small_uk = ""
        collection.save(update_fields=["alt_large_uk", "alt_small_uk"])
        stored_19 = f"{PREFIX}/gestia_19.webp"
        row = HomeCollectionImage(collection=collection, sort=0, alt_uk="старе")
        row.image.name = stored_19
        row.save()
        foreign = HomeCollectionImage(collection=collection, sort=9, alt_uk="чуже")
        foreign.image.name = "home/collections/gallery/kept.webp"
        foreign.save()
        payloads = {
            "gestia_17.webp": self._write("gestia_17.webp", (17, 1, 1)),
            "gestia_17_card.webp": self._write("gestia_17_card.webp", (17, 2, 2)),
            "gestia_18_card.webp": self._write("gestia_18_card.webp", (18, 3, 3)),
            "gestia_19.webp": self._write("gestia_19.webp", (19, 4, 4)),
        }
        tartan = HomeCollection.objects.filter(slug="tartan").first()
        tartan_large = tartan.image_large.name if tartan else None

        out, err = self._call()
        self.assertGreater(_changes(out), 0)
        self.assertIn("gestia_21.webp", err)
        self.assertNotIn("gestia_13.webp", err)
        self.assertIn("gestia_24.webp", err)

        collection.refresh_from_db()
        product.refresh_from_db()
        row.refresh_from_db()
        foreign.refresh_from_db()
        self.assertEqual(collection.image_large.name, f"{PREFIX}/gestia_17.webp")
        self.assertEqual(collection.image_small.name, f"{PREFIX}/gestia_18_card.webp")
        self.assertEqual(collection.alt_large_uk, collection.title_uk)
        self.assertEqual(collection.alt_small_uk, collection.title_uk)
        self.assertEqual(product.card_image.name, f"{PREFIX}/gestia_17_card.webp")
        self.assertEqual(product.cover.image.name, f"{PREFIX}/gestia_17_card.webp")
        self.assertEqual(row.product_id, product.pk)
        self.assertFalse(foreign.product_id)
        self.assertEqual(row.image.name, stored_19)
        self.assertEqual(row.sort, 2)
        self.assertEqual(row.alt_uk, collection.title_uk)
        self.assertEqual(collection.gallery_images.count(), 2)
        self.assertEqual(foreign.image.name, "home/collections/gallery/kept.webp")
        self.assertEqual(foreign.sort, 9)
        self.assertEqual(foreign.alt_uk, "чуже")
        if tartan is not None:
            tartan.refresh_from_db()
            self.assertEqual(tartan.image_large.name, tartan_large)
        media = Path(self.media_dir.name)
        self.assertEqual((media / stored_19).read_bytes(), payloads["gestia_19.webp"])

        again, _err = self._call()
        self.assertEqual(_changes(again), 0)
        self.assertEqual(collection.gallery_images.count(), 2)

        (media / stored_19).write_bytes(b"not-the-original")
        other_bytes = (media / PREFIX / "gestia_17.webp").read_bytes()
        third, _err = self._call()
        copied = [line for line in third.splitlines() if line.startswith("COPIED ")]
        self.assertEqual(copied, [f"COPIED {stored_19}"])
        self.assertNotIn("UPDATED ", third)
        self.assertEqual(_changes(third), 1)
        self.assertEqual((media / stored_19).read_bytes(), payloads["gestia_19.webp"])
        self.assertEqual((media / PREFIX / "gestia_17.webp").read_bytes(), other_bytes)
        self.assertEqual(HomeCollectionImage.objects.filter(collection=collection, image=stored_19).count(), 1)

        fourth, _err = self._call()
        self.assertEqual(_changes(fourth), 0)

    def test_legacy_baroko_slug_and_sku_are_found(self):
        HomeCollection.objects.filter(slug="ukrainske-baroko").update(slug="ukrainske-baroko-held")
        Product.objects.filter(sku="COL-BAROKO").update(sku="COL-BAROKO-HELD")
        category = Category.objects.order_by("pk").first()
        if category is None:
            category = Category.objects.create(slug="attach-baroko", name_uk="Каталог")
        product, _created = Product.objects.get_or_create(
            sku="COL-BOROKKO",
            defaults={
                "category": category,
                "slug": "legacy-baroko",
                "name_uk": "Бароко",
                "price_uah": Decimal("1.00"),
                "price_eur": Decimal("1.00"),
                "stock_qty": 1,
            },
        )
        collection, _created = HomeCollection.objects.get_or_create(
            slug="ukrainske-borokko",
            defaults={"title_uk": "Бароко"},
        )
        self._write("gestia_01.webp", (21, 21, 21))
        self._write("gestia_01_card.webp", (22, 22, 22))
        self._call()
        collection.refresh_from_db()
        product.refresh_from_db()
        self.assertEqual(
            (collection.image_large.name, product.card_image.name),
            (f"{PREFIX}/gestia_01.webp", f"{PREFIX}/gestia_01_card.webp"),
        )
        self.assertEqual(product.cover.image.name, f"{PREFIX}/gestia_01_card.webp")

    def test_addon_didukh_card_image_second_run_is_clean(self):
        category = Category.objects.order_by("pk").first()
        if category is None:
            category = Category.objects.create(slug="attach-addon", name_uk="Каталог")
        product, _created = Product.objects.get_or_create(
            sku="ADD-DIDUKH",
            defaults={
                "category": category,
                "slug": "didukh-z-pshenytsi",
                "name_uk": "Дідух з пшениці",
                "price_uah": Decimal("1.00"),
                "price_eur": Decimal("1.00"),
                "stock_qty": 1,
            },
        )
        self._write("addon_didukh_card.webp", (30, 11, 30))
        self._call()
        product.refresh_from_db()
        self.assertEqual(product.card_image.name, f"{PREFIX}/addon_didukh_card.webp")
        self.assertEqual(product.cover.image.name, f"{PREFIX}/addon_didukh_card.webp")
        again, _err = self._call()
        self.assertEqual(_changes(again), 0)
