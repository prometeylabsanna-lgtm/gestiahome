import tempfile
from decimal import Decimal
from io import BytesIO

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from src.catalog.admin import CategoryAdmin, GALLERY_HINT, ProductImageInline, SubcategoryAdmin
from src.catalog.admin_product_form import ATTR_PREFIX, ProductAdminForm
from src.content.models import HomeCollection
from src.catalog.models import (
    Category,
    Product,
    ProductAttribute,
    ProductAttributeGroup,
    ProductImage,
    ProductSet,
)


class CatalogLanguageTabTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.media = override_settings(MEDIA_ROOT=self.tmp.name)
        self.media.enable()
        self.user = User.objects.create_superuser("catalog", "catalog@example.com", "pass-word-9")
        self.client.force_login(self.user)
        self.category = Category.objects.create(slug="cat", name_uk="Каталог")
        self.group = ProductAttributeGroup.objects.create(slug="style", name_uk="Стиль")
        self.attribute = ProductAttribute.objects.create(group=self.group, slug="scandi", name_uk="Сканді")
        self.product_set = ProductSet.objects.create(slug="set", name_uk="Сет")
        self.product = Product.objects.create(
            category=self.category,
            product_set=self.product_set,
            sku="BOX",
            slug="box",
            name_uk="Бокс",
            price_uah=Decimal("10"),
            price_eur=Decimal("1"),
            stock_qty=1,
        )

    def tearDown(self):
        self.media.disable()
        self.tmp.cleanup()

    def test_translated_forms_use_language_tabs(self):
        pages = (
            reverse("admin:catalog_product_change", args=[self.product.pk]),
            reverse("admin:catalog_category_change", args=[self.category.pk]),
            reverse("admin:catalog_subcategory_add"),
            reverse("admin:catalog_productattribute_change", args=[self.attribute.pk]),
            reverse("admin:catalog_productattributegroup_change", args=[self.group.pk]),
        )
        for url in pages:
            page = self.client.get(url)
            self.assertEqual(page.status_code, 200, url)
            self.assertContains(page, "Українська")
            self.assertContains(page, "English")
            self.assertContains(page, "Français")
            self.assertContains(page, "activeFieldsetTab")

    def test_product_gallery_is_stacked_and_sortable(self):
        self.assertEqual(ProductImageInline.ordering_field, "sort")
        self.assertTrue(ProductImageInline.hide_ordering_field)
        self.assertEqual(ProductImageInline.extra, 1)
        self.assertTrue(ProductImageInline.tab)
        raw = BytesIO()
        Image.new("RGB", (4, 4), (1, 2, 3)).save(raw, format="PNG")
        ProductImage.objects.create(
            product=self.product,
            image=SimpleUploadedFile("shot.png", raw.getvalue(), content_type="image/png"),
            sort=0,
        )
        page = self.client.get(reverse("admin:catalog_product_change", args=[self.product.pk]))
        self.assertContains(page, "gestia-product-gallery")
        self.assertNotContains(page, 'name="card_image"')
        self.assertNotContains(page, "js/admin/product_photos.js")
        self.assertContains(page, 'name="images-0-show_on_home"')
        self.assertContains(page, 'name="images-0-show_in_menu"')
        self.assertContains(page, "На головній")
        self.assertContains(page, "У меню")
        self.assertContains(page, 'data-ordering-field="sort"')
        self.assertContains(page, "x-sort:handle")
        self.assertContains(page, "gestia-admin-thumb")
        self.assertContains(page, GALLERY_HINT)
        self.assertContains(page, "product_gallery.css")

    def test_filter_fields_list_group_values(self):
        form = ProductAdminForm()
        name = f"{ATTR_PREFIX}{self.group.pk}"
        field = form.fields[name]
        css = field.widget.attrs.get("class", "")
        tokens = css.split()
        self.assertIn("unfold-admin-autocomplete", tokens)
        self.assertNotIn("admin-autocomplete", tokens)
        self.assertIn(self.attribute, field.queryset)
        page = self.client.get(reverse("admin:catalog_product_add"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, f'name="{name}"')
        self.assertContains(page, f'<option value="{self.attribute.pk}">')
        self.assertContains(page, "Сканді")

    def test_collection_bucket_is_hidden_from_the_category_list(self):
        hidden = Category.objects.get(slug="kolektsiini-dodatky")
        page = self.client.get(reverse("admin:catalog_category_changelist"))
        self.assertContains(page, "Каталог")
        self.assertNotContains(page, "Доповнення колекцій")
        change = self.client.get(reverse("admin:catalog_category_change", args=[hidden.pk]))
        self.assertEqual(change.status_code, 302)
        self.assertEqual(change.url, "/admin/")

    def test_category_list_is_sortable_without_a_number_field(self):
        self.assertEqual(CategoryAdmin.ordering_field, "sort")
        self.assertTrue(CategoryAdmin.hide_ordering_field)
        page = self.client.get(reverse("admin:catalog_category_changelist"))
        self.assertContains(page, 'data-ordering-field="sort"')
        self.assertContains(page, "x-sort:handle")
        self.assertContains(page, "Святкові бокси")
        self.assertNotContains(page, "Підсвічники")
        change = self.client.get(reverse("admin:catalog_category_change", args=[self.category.pk]))
        self.assertNotContains(change, 'name="sort"')
        self.assertNotContains(change, 'name="parent"')
        created = self.client.post(
            reverse("admin:catalog_category_add"),
            {"name_uk": "Нова гілка", "name_en": "", "is_active": "on"},
        )
        self.assertEqual(created.status_code, 302)
        row = Category.objects.get(slug="nova-hilka")
        self.assertGreater(row.sort, 0)
        self.assertIsNone(row.parent_id)

    def test_product_category_picker_nests_subcategories(self):
        napkin = Category.objects.get(slug="servetky")
        hidden = Category.objects.get(slug="kolektsiini-dodatky")
        page = self.client.get(reverse("admin:catalog_product_add"))
        self.assertContains(page, "gestia-catpick")
        self.assertContains(page, "data-gestia-catpick")
        self.assertContains(page, "css/admin/category_picker.css")
        self.assertContains(page, "js/admin/category_picker.js")
        self.assertContains(page, "Столові аксесуари")
        self.assertContains(page, "Підсвічники")
        self.assertContains(page, f'data-id="{napkin.pk}"')
        self.assertContains(page, "Серветки")
        self.assertContains(page, "Столові аксесуари → Серветки")
        self.assertContains(page, "has-sub")
        self.assertContains(page, "data-gestia-catpick-more")
        self.assertNotContains(page, "Доповнення колекцій")
        self.assertNotContains(page, f'data-id="{hidden.pk}"')
        change = self.client.get(reverse("admin:catalog_product_change", args=[self.product.pk]))
        self.assertContains(change, "gestia-catpick")
        self.assertContains(change, f'value="{self.category.pk}"')
        listing = self.client.get(reverse("admin:catalog_category_changelist"))
        self.assertNotContains(listing, "Підсвічники")

    def test_subcategory_list_is_separate_and_sortable(self):
        self.assertEqual(SubcategoryAdmin.ordering_field, "sort")
        self.assertTrue(SubcategoryAdmin.hide_ordering_field)
        page = self.client.get(reverse("admin:catalog_subcategory_changelist"))
        self.assertContains(page, 'data-ordering-field="sort"')
        self.assertContains(page, "x-sort:handle")
        results = page.content.decode().split('id="result_list"', 1)[1].split("</table>", 1)[0]
        self.assertIn("Підсвічники", results)
        self.assertNotIn("Святкові бокси", results)
        section = Category.objects.get(slug="stolovi-aksesuary")
        created = self.client.post(
            reverse("admin:catalog_subcategory_add"),
            {"name_uk": "Вази", "name_en": "", "parent": section.pk, "is_active": "on"},
        )
        self.assertEqual(created.status_code, 302)
        row = Category.objects.get(slug="vazy")
        self.assertEqual(row.parent_id, section.pk)
        child = Category.objects.get(slug="pidsvichnyky")
        opened = self.client.get(reverse("admin:catalog_category_change", args=[child.pk]))
        self.assertEqual(opened.status_code, 302)
        self.assertEqual(
            opened.url,
            reverse("admin:catalog_subcategory_change", args=[child.pk]),
        )

    def test_filter_group_shows_existing_values_and_a_blank_row(self):
        group = ProductAttributeGroup.objects.create(slug="color-admin", name_uk="Колір")
        ProductAttribute.objects.create(group=group, slug="white", name_uk="Білий", sort=1)
        page = self.client.get(reverse("admin:catalog_productattributegroup_change", args=[group.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Білий")
        self.assertContains(page, "gestia-value-add")
        self.assertContains(page, "Додати")
        self.assertNotContains(page, 'name="values-0-name_uk"')
        add = self.client.get(reverse("admin:catalog_productattribute_add") + f"?group={group.pk}")
        self.assertContains(add, 'name="sort"')
        self.assertContains(add, "gestia-sort")
        self.assertContains(add, 'maxlength="3"')

    def test_admin_creates_product_without_slug(self):
        url = reverse("admin:catalog_product_add")
        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'name="slug"')
        self.assertNotContains(page, 'name="media_kind"')
        self.assertNotContains(page, 'name="images-0-media_kind"')
        payload = {
            "category": self.category.pk,
            "sku": "NEW-BOX",
            "name_uk": "Бокс «Різдвяний»",
            "price_uah": "1980",
            "price_eur": "45",
            "stock_status": Product.Stock.IN_STOCK,
            "stock_qty": 1,
            "is_active": "on",
            "sort": 0,
            "_save": "1",
            "images-TOTAL_FORMS": "0",
            "images-INITIAL_FORMS": "0",
            "images-MIN_NUM_FORMS": "0",
            "images-MAX_NUM_FORMS": "1000",
            "collection_photos-TOTAL_FORMS": "0",
            "collection_photos-INITIAL_FORMS": "0",
            "collection_photos-MIN_NUM_FORMS": "0",
            "collection_photos-MAX_NUM_FORMS": "1000",
        }
        resp = self.client.post(url, payload, follow=False)
        if Product.objects.filter(sku="NEW-BOX").count() != 1:
            body = resp.content.decode(errors="replace")
            # keep the failure short: list errorlist texts
            import re
            errs = re.findall(r'class="[^"]*errorlist[^"]*"[^>]*>.*?</ul>', body, re.S)
            msgs = "; ".join(" ".join(re.sub("<[^>]+>", " ", e).split()) for e in errs[:8])
            self.fail(f"product not created status={resp.status_code} errors={msgs or body[:500]}")
        product = Product.objects.get(sku="NEW-BOX")
        self.assertEqual(product.slug, "boks-rizdvianyi")
        # existing slugs stay
        self.product.refresh_from_db()
        self.assertEqual(self.product.slug, "box")
        self.assertFalse(HomeCollection.objects.filter(product=product).exists())

    def test_collection_tab_creates_home_collection(self):
        url = reverse("admin:catalog_product_change", args=[self.product.pk])
        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'name="col_page"')
        self.assertContains(page, "Сторінка колекції")
        payload = {
            "category": self.category.pk,
            "sku": self.product.sku,
            "name_uk": self.product.name_uk,
            "price_uah": "10",
            "price_eur": "1",
            "stock_status": Product.Stock.IN_STOCK,
            "stock_qty": 1,
            "is_active": "on",
            "sort": 0,
            "col_page": "on",
            "col_label_uk": "Колекція",
            "col_story_uk": "<p>Історія боксу</p>",
            "_save": "1",
            "images-TOTAL_FORMS": "0",
            "images-INITIAL_FORMS": "0",
            "images-MIN_NUM_FORMS": "0",
            "images-MAX_NUM_FORMS": "1000",
            "collection_photos-TOTAL_FORMS": "0",
            "collection_photos-INITIAL_FORMS": "0",
            "collection_photos-MIN_NUM_FORMS": "0",
            "collection_photos-MAX_NUM_FORMS": "1000",
        }
        resp = self.client.post(url, payload, follow=False)
        self.assertEqual(resp.status_code, 302, resp.content.decode(errors="replace")[:500])
        collection = HomeCollection.objects.get(product=self.product)
        self.assertTrue(collection.is_active)
        self.assertEqual(collection.slug, self.product.slug)
        self.assertEqual(collection.title_uk, self.product.name_uk)
        self.assertIn("Історія боксу", collection.story_uk)
