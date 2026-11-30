import re
import tempfile
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.forms import BooleanField
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from src.catalog.models import Category, Product
from src.content.models import HomeBlock, HomeCollection
from src.core.admin_base import AdminImagePreviewWidget


class _ChangeFormNames(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.names = []
        self.enctype = ""

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "form" and data.get("id") == "product_form":
            self.depth += 1
            self.enctype = data.get("enctype", "")
            return
        if self.depth and tag in {"input", "textarea", "select"} and data.get("name"):
            self.names.append(data["name"])

    def handle_endtag(self, tag):
        if tag == "form" and self.depth:
            self.depth -= 1


def _jpeg(name, seed, width=640, height=480):
    raw = bytearray(width * height * 3)
    state = seed & 0xFFFFFFFF
    for index in range(len(raw)):
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        raw[index] = (state >> 16) & 0xFF
    image = Image.frombytes("RGB", (width, height), bytes(raw))
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    payload = buffer.getvalue()
    return SimpleUploadedFile(name, payload, content_type="image/jpeg"), payload


def _plain_value(value):
    if value is None:
        return ""
    if hasattr(value, "pk"):
        return "" if value.pk is None else str(value.pk)
    return str(value)


def _copy_form(form, data):
    for name, field in form.fields.items():
        if getattr(field.widget, "needs_multipart_form", False):
            continue
        raw = form[name].value()
        key = form.add_prefix(name)
        if isinstance(field, BooleanField):
            if raw:
                data[key] = "on"
            continue
        if isinstance(raw, (list, tuple)):
            data[key] = [_plain_value(item) for item in raw]
            continue
        data[key] = _plain_value(raw)


def _error_text(response):
    body = response.content.decode(errors="replace")
    found = re.findall(r'class="[^"]*errorlist[^"]*"[^>]*>.*?</ul>', body, flags=re.S)
    texts = [" ".join(re.sub(r"<[^>]+>", " ", item).split()) for item in found[:12]]
    return "; ".join(text for text in texts if text) or body[:700]


class HomeCollectionAdminPhotoTests(TestCase):
    def setUp(self):
        cache.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.media = override_settings(MEDIA_ROOT=self.tmp.name)
        self.media.enable()
        self.user = User.objects.create_superuser("photos", "photos@example.com", "pass-word-9")
        self.client.force_login(self.user)
        self.block, _created = HomeBlock.objects.get_or_create(
            key=HomeBlock.Key.COLLECTIONS,
            defaults={
                "title_uk": "Колекції",
                "link_uk": "Традиції",
                "cta_uk": "Детальніше",
                "sort": 2,
            },
        )
        self.category = Category.objects.create(slug="korinna-cat", name_uk="Коріння")
        self.product = Product.objects.create(
            category=self.category,
            sku="COL-KORINNA-UP",
            slug="korinna-upload",
            name_uk="Коріння",
            price_uah=10,
            price_eur=1,
            stock_qty=1,
        )
        self.collection = HomeCollection(
            block=self.block,
            product=self.product,
            title_uk="Коріння",
            slug="korinna-upload",
            label_uk="Колекція",
            text_uk="<p>Текст</p>",
            is_active=True,
            sort=1,
        )
        large, _payload = _jpeg("korinna-large.jpg", 11, width=80, height=60)
        small, _payload = _jpeg("korinna-small.jpg", 12, width=80, height=60)
        self.collection.image_large = large
        self.collection.image_small = small
        self.collection.save()
        self.old_large = self.collection.image_large.name
        self.old_small = self.collection.image_small.name

    def tearDown(self):
        self.media.disable()
        self.tmp.cleanup()
        cache.clear()

    def test_change_form_replaces_both_photos_and_home_uses_new_urls(self):
        url = reverse("admin:catalog_product_change", args=[self.product.pk])
        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        html = page.content.decode()
        parsed = _ChangeFormNames()
        parsed.feed(html)
        self.assertEqual(parsed.enctype, "multipart/form-data")
        field_limit = settings.DATA_UPLOAD_MAX_NUMBER_FIELDS
        memory_limit = settings.DATA_UPLOAD_MAX_MEMORY_SIZE
        self.assertLess(len(parsed.names), field_limit, f"POST fields {len(parsed.names)}")
        self.assertLess(len(set(parsed.names)), field_limit)

        adminform = page.context["adminform"].form
        data = {}
        _copy_form(adminform, data)
        for inline in page.context["inline_admin_formsets"]:
            formset = inline.formset
            for name, field in formset.management_form.fields.items():
                value = formset.management_form.initial.get(name, field.initial)
                data[formset.management_form.add_prefix(name)] = "" if value is None else str(value)
            for form in formset.forms:
                _copy_form(form, data)
        data["col_page"] = "on"
        data.pop("col_image_large-clear", None)
        data.pop("col_image_small-clear", None)
        data["_save"] = "Зберегти"

        large_file, large_bytes = _jpeg("10.jpg", 101, width=480, height=360)
        small_file, small_bytes = _jpeg("15.jpg", 151, width=480, height=360)
        self.assertGreater(len(large_bytes), 10_000)
        self.assertLess(len(large_bytes), 180_000)
        self.assertGreater(len(small_bytes), 10_000)
        self.assertLess(len(small_bytes), 180_000)
        self.assertLess(len(large_bytes) + len(small_bytes), memory_limit)
        self.assertLess(len(data) + 2, field_limit)

        saved = self.client.post(
            url,
            {**data, "col_image_large": large_file, "col_image_small": small_file},
        )
        self.assertEqual(saved.status_code, 302, _error_text(saved))
        self.collection.refresh_from_db()
        self.assertEqual(Path(self.collection.image_large.name).stem, "10")
        self.assertEqual(Path(self.collection.image_large.name).suffix, ".webp")
        self.assertEqual(Path(self.collection.image_small.name).stem, "15")
        self.assertEqual(Path(self.collection.image_small.name).suffix, ".webp")
        self.assertNotEqual(self.collection.image_large.name, self.old_large)
        self.assertNotEqual(self.collection.image_small.name, self.old_small)
        with Image.open(self.collection.image_large.path) as image:
            self.assertEqual(image.format, "WEBP")
        with Image.open(self.collection.image_small.path) as image:
            self.assertEqual(image.format, "WEBP")

        cache.clear()
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertContains(home, self.collection.image_large.url)
        self.assertContains(home, self.collection.image_small.url)
        self.assertNotContains(home, "korinna-large")
        self.assertNotContains(home, "korinna-small")

    def test_widget_exposes_preview_hooks_and_script(self):
        widget = AdminImagePreviewWidget()
        empty = widget.render("image_large", None, attrs={"id": "id_image_large"})
        self.assertIn("data-gestia-file", empty)
        self.assertIn("data-gestia-file-input", empty)
        self.assertIn("data-gestia-file-name", empty)
        self.assertIn("data-gestia-file-img", empty)
        self.assertIn("data-gestia-file-pending", empty)
        self.assertIn("Буде завантажено після збереження", empty)
        self.assertIn("js/admin/image_preview.js", "".join(widget.media._js))

        class _Stored:
            url = "/media/home/collections/korinna-large.webp"

            def __str__(self):
                return "home/collections/korinna-large.webp"

        filled = widget.render("image_large", _Stored(), attrs={"id": "id_image_large"})
        self.assertIn("data-gestia-file-clear", filled)
        self.assertIn("Очистити", filled)
        self.assertIn("data-gestia-file-img", filled)
