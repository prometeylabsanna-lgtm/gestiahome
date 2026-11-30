from decimal import Decimal
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image

from src.catalog.models import Category, Product, ProductImage
from src.content.media import MediaChoice


def _video(name="clip.mp4"):
    return SimpleUploadedFile(name, b"fake-mp4", content_type="video/mp4")


def _png(name="shot.png"):
    raw = BytesIO()
    Image.new("RGB", (4, 4), (1, 2, 3)).save(raw, format="PNG")
    return SimpleUploadedFile(name, raw.getvalue(), content_type="image/png")


class CatalogMediaChoiceTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(slug="cat", name_uk="Каталог")
        self.product = Product.objects.create(
            category=self.category,
            sku="SKU-1",
            slug="box",
            name_uk="Бокс",
            price_uah=Decimal("10"),
            price_eur=Decimal("1"),
            stock_qty=1,
        )

    def test_category_shows_video(self):
        self.category.media_kind = MediaChoice.Kind.VIDEO
        self.category.video = _video()
        self.category.save()
        self.assertTrue(self.category.shows_video)
        self.assertIsNone(self.category.still_image)

    def test_product_card_media_uses_first_gallery(self):
        first = ProductImage.objects.create(
            product=self.product,
            image=_png("first.png"),
            sort=0,
        )
        ProductImage.objects.create(
            product=self.product,
            image=_png("second.png"),
            sort=1,
        )
        self.product.card_image = _png("legacy.png")
        self.product.video = _video("card.mp4")
        self.product.save()
        self.assertEqual(self.product.card_media.pk, first.pk)
        self.assertIn("first", self.product.card_photo_url)

    def test_home_and_menu_use_flagged_photos(self):
        first = ProductImage.objects.create(
            product=self.product,
            image=_png("card.png"),
            sort=0,
        )
        home = ProductImage.objects.create(
            product=self.product,
            image=_png("home.png"),
            sort=1,
            show_on_home=True,
        )
        menu = ProductImage.objects.create(
            product=self.product,
            image=_png("menu.png"),
            sort=2,
            show_in_menu=True,
        )
        self.assertEqual(self.product.card_media.pk, first.pk)
        self.assertEqual(self.product.home_media.pk, home.pk)
        self.assertEqual(self.product.menu_media.pk, menu.pk)

    def test_home_and_menu_fall_back_to_first_photo(self):
        first = ProductImage.objects.create(
            product=self.product,
            image=_png("only.png"),
            sort=0,
        )
        self.assertEqual(self.product.home_media.pk, first.pk)
        self.assertEqual(self.product.menu_media.pk, first.pk)

    def test_product_card_falls_back_to_cover_video(self):
        shot = ProductImage(product=self.product, sort=0)
        shot.media_kind = MediaChoice.Kind.VIDEO
        shot.video = _video("cover.mp4")
        shot.save()
        self.assertTrue(self.product.shows_card_video)
        self.assertEqual(self.product.card_media.pk, shot.pk)

    def test_gallery_video_shows_even_if_kind_is_photo(self):
        shot = ProductImage(product=self.product, sort=0)
        shot.media_kind = MediaChoice.Kind.PHOTO
        shot.video = _video("auto.mp4")
        shot.save()
        self.assertTrue(shot.shows_video)
        shot.refresh_from_db()
        self.assertEqual(shot.media_kind, MediaChoice.Kind.VIDEO)

    def test_gallery_item_blank_image_ok_with_video(self):
        shot = ProductImage(product=self.product, sort=1)
        shot.media_kind = MediaChoice.Kind.VIDEO
        shot.video = _video("shot.mp4")
        shot.save()
        self.assertTrue(shot.shows_video)
        self.assertFalse(bool(shot.image))

    def test_pdp_gallery_renders_extra_photo_and_video(self):
        raw = BytesIO()
        Image.new("RGB", (4, 4), (10, 20, 30)).save(raw, format="PNG")
        ProductImage.objects.create(
            product=self.product,
            image=SimpleUploadedFile("shot.png", raw.getvalue(), content_type="image/png"),
            sort=0,
        )
        clip = ProductImage(product=self.product, sort=1)
        clip.media_kind = MediaChoice.Kind.VIDEO
        clip.video = _video("pdp.mp4")
        clip.save()
        page = self.client.get("/tovar/box/")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "nd-pdp-gallery__item", count=2)
        self.assertContains(page, "<video")
        self.assertContains(page, "/media/products/video/")
        self.assertContains(page, "/media/products/shot")

    def test_pdp_gallery_css_keeps_gap(self):
        css = (
            Path(settings.BASE_DIR) / "src" / "core" / "static" / "css" / "nd" / "product.css"
        ).read_text(encoding="utf-8")
        self.assertIn("gap: var(--nd-pdp-gallery-gap)", css)
        desktop = css.split("@media (min-width: 700px)")[1].split("@media")[0]
        self.assertIn("gap: var(--nd-pdp-gallery-gap)", desktop)
        self.assertNotIn("gap: 0", desktop)
