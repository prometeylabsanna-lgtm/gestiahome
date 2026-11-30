import tempfile
from decimal import Decimal
from io import BytesIO

from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from src.catalog.models import Category, Product
from src.core.images import MAX_PIXELS, encode_upload
from src.core.uploads import (
    IMAGE_TOO_BIG,
    VIDEO_HINT,
    VIDEO_TOO_BIG,
    UploadSizeValidator,
    annotate_upload,
)


def _jpeg(size):
    raw = BytesIO()
    Image.new("RGB", size, (8, 8, 8)).save(raw, format="JPEG")
    return raw.getvalue()


class UploadLimitTests(TestCase):
    def test_new_video_over_limit_is_rejected_without_reading_bytes(self):
        validator = UploadSizeValidator(100, VIDEO_TOO_BIG)

        class Big:
            _committed = False
            name = "clip.mp4"
            size = 101

        with self.assertRaises(ValidationError) as caught:
            validator(Big())
        self.assertIn(VIDEO_TOO_BIG, caught.exception.messages)

    def test_saved_file_and_missing_size_do_not_block(self):
        validator = UploadSizeValidator(100, IMAGE_TOO_BIG)

        class Saved:
            _committed = True
            name = "old.jpg"
            size = 10_000

        class Missing:
            _committed = False
            name = "new.jpg"

            @property
            def size(self):
                raise OSError("gone")

        validator(Saved())
        validator(Missing())
        validator(None)

    def test_pixel_cap_does_not_decode(self):
        payload = _jpeg((30, 20))
        uploaded = SimpleUploadedFile("wide.jpg", payload, "image/jpeg")
        from src.core import images as image_mod

        previous = image_mod.MAX_PIXELS
        image_mod.MAX_PIXELS = 10
        try:
            self.assertIsNone(encode_upload(uploaded, "wide.jpg"))
        finally:
            image_mod.MAX_PIXELS = previous
        self.assertGreater(MAX_PIXELS, 48_000_000)

    def test_heic_becomes_webp_and_broken_heic_is_rejected(self):
        raw = BytesIO()
        Image.new("RGB", (8, 6), (20, 30, 40)).save(raw, format="HEIF")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with override_settings(MEDIA_ROOT=tmp.name):
            category = Category(name_uk="Айфон", slug="aifon")
            category.image = SimpleUploadedFile("phone.heic", raw.getvalue(), "image/heic")
            category.save()
            self.assertTrue(category.image.name.endswith(".webp"))
            with Image.open(category.image.path) as saved:
                self.assertEqual(saved.format, "WEBP")
            broken = Category(name_uk="Битий", slug="bytyi-heic")
            broken.image = SimpleUploadedFile("bad.heic", b"not-heic", "image/heic")
            with self.assertRaises(ValidationError):
                broken.save()

    def test_product_form_shows_weight_hints(self):
        user = User.objects.create_superuser("media", "media@example.com", "pass-word-9")
        self.client.force_login(user)
        category = Category.objects.create(slug="cat", name_uk="Каталог")
        product = Product.objects.create(
            category=category,
            sku="BOX",
            slug="box",
            name_uk="Бокс",
            price_uah=Decimal("10"),
            price_eur=Decimal("1"),
            stock_qty=1,
        )
        page = self.client.get(reverse("admin:catalog_product_change", args=[product.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "До 24 МБ")
        self.assertContains(page, "HEIC")
        self.assertContains(page, VIDEO_HINT)
        self.assertContains(page, "gestia-upload-limit")

    def test_annotate_video_and_favicon(self):
        video = forms.FileField(required=False)
        video.help_text = "MP4 або WEBM."
        annotate_upload("video", video)
        self.assertIn("до 100 МБ", str(video.help_text))
        favicon = forms.FileField(required=False)
        annotate_upload("favicon", favicon)
        self.assertIn("До 1 МБ", str(favicon.help_text))
