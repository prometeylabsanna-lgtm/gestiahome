import tempfile
from decimal import Decimal
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import translation
from PIL import Image

from src.catalog.models import Category, Product


def _png():
    buffer = BytesIO()
    Image.new("RGB", (8, 8), (20, 20, 20)).save(buffer, format="PNG")
    return SimpleUploadedFile("cover.png", buffer.getvalue(), "image/png")


class CategoryCoverTests(TestCase):
    def setUp(self):
        translation.activate("uk")
        self.tmp = tempfile.TemporaryDirectory()
        self.media = override_settings(MEDIA_ROOT=self.tmp.name)
        self.media.enable()
        self.addCleanup(self.media.disable)
        self.addCleanup(self.tmp.cleanup)
        self.category = Category.objects.create(
            slug="cover-cat",
            name_uk="З обкладинкою",
            is_active=True,
        )
        self.category.image = _png()
        self.category.save()
        Product.objects.create(
            category=self.category,
            sku="COVER1",
            slug="cover-box",
            name_uk="Бокс",
            price_uah=Decimal("10"),
            price_eur=Decimal("1"),
            stock_qty=1,
            is_active=True,
        )

    def test_category_page_hides_uploaded_image(self):
        page = self.client.get("/katalog/cover-cat/")
        self.assertNotContains(page, "nd-cat__cover")
        self.assertNotContains(page, self.category.image.url)
        self.assertNotContains(page, "catalog-cover.css")

    def test_catalog_index_has_no_category_cover(self):
        page = self.client.get("/katalog/")
        self.assertNotContains(page, "nd-cat__cover")
