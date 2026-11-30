"""Поля сторінки колекції на формі товару."""

from django import forms

from src.catalog.models import Product
from src.content.media import IMAGE_VALIDATOR
from src.content.models import HomeBlock, HomeCollection, HomeCollectionImage
from src.core.admin_base import AdminImagePreviewWidget, GestiaTabularInline
from src.core.admin_hints import (
    ALT_HINT,
    BOX_ITEMS,
    COL_ADDONS,
    COL_LABEL,
    COL_PAGE,
    COL_STORY,
    COL_TEXT,
    IMAGE_LARGE,
    IMAGE_SMALL,
    apply_hints,
)

COL_UK_FIELDS = (
    "col_page",
    "col_label_uk",
    "col_text_uk",
    "col_story_uk",
    "col_box_items_uk",
    "col_image_large",
    "col_image_small",
    "col_alt_large_uk",
    "col_alt_small_uk",
    "col_addons",
)
COL_EN_FIELDS = (
    "col_label_en",
    "col_text_en",
    "col_story_en",
    "col_box_items_en",
    "col_alt_large_en",
    "col_alt_small_en",
)
COL_FR_FIELDS = tuple(name.replace("_en", "_fr") for name in COL_EN_FIELDS)
COL_ALL_FIELDS = COL_UK_FIELDS + COL_EN_FIELDS + COL_FR_FIELDS
COL_TINY_FIELDS = (
    "col_text_uk",
    "col_text_en",
    "col_text_fr",
    "col_story_uk",
    "col_story_en",
    "col_story_fr",
)
COL_HINTS = {
    "col_page": COL_PAGE,
    "col_addons": COL_ADDONS,
    "col_image_large": IMAGE_LARGE,
    "col_image_small": IMAGE_SMALL,
    "col_label_uk": COL_LABEL,
    "col_label_en": COL_LABEL,
    "col_label_fr": COL_LABEL,
    "col_text_uk": COL_TEXT,
    "col_text_en": COL_TEXT,
    "col_text_fr": COL_TEXT,
    "col_story_uk": COL_STORY,
    "col_story_en": COL_STORY,
    "col_story_fr": COL_STORY,
    "col_box_items_uk": BOX_ITEMS,
    "col_box_items_en": BOX_ITEMS,
    "col_box_items_fr": BOX_ITEMS,
    "col_alt_large_uk": ALT_HINT,
    "col_alt_large_en": ALT_HINT,
    "col_alt_large_fr": ALT_HINT,
    "col_alt_small_uk": ALT_HINT,
    "col_alt_small_en": ALT_HINT,
    "col_alt_small_fr": ALT_HINT,
}


def collection_of(product):
    if product is None or not product.pk:
        return None
    return product.home_collections_as_main.order_by("sort", "id").first()


class ProductCollectionFields(forms.Form):
    col_page = forms.BooleanField(label="Сторінка колекції", required=False)
    col_label_uk = forms.CharField(label="Підпис", max_length=120, required=False)
    col_label_en = forms.CharField(label="Підпис (EN)", max_length=120, required=False)
    col_label_fr = forms.CharField(label="Підпис (FR)", max_length=120, required=False)
    col_text_uk = forms.CharField(label="Текст на головній", required=False, widget=forms.Textarea)
    col_text_en = forms.CharField(label="Текст на головній (EN)", required=False, widget=forms.Textarea)
    col_text_fr = forms.CharField(label="Текст на головній (FR)", required=False, widget=forms.Textarea)
    col_story_uk = forms.CharField(label="Історія", required=False, widget=forms.Textarea)
    col_story_en = forms.CharField(label="Історія (EN)", required=False, widget=forms.Textarea)
    col_story_fr = forms.CharField(label="Історія (FR)", required=False, widget=forms.Textarea)
    col_box_items_uk = forms.CharField(
        label="У боксі",
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
    )
    col_box_items_en = forms.CharField(
        label="У боксі (EN)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
    )
    col_box_items_fr = forms.CharField(
        label="У боксі (FR)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
    )
    col_image_large = forms.ImageField(
        label="Велике фото",
        required=False,
        widget=AdminImagePreviewWidget,
        validators=[IMAGE_VALIDATOR],
    )
    col_image_small = forms.ImageField(
        label="Мале фото",
        required=False,
        widget=AdminImagePreviewWidget,
        validators=[IMAGE_VALIDATOR],
    )
    col_alt_large_uk = forms.CharField(label="Alt великого фото", max_length=200, required=False)
    col_alt_large_en = forms.CharField(label="Alt великого фото (EN)", max_length=200, required=False)
    col_alt_large_fr = forms.CharField(label="Alt великого фото (FR)", max_length=200, required=False)
    col_alt_small_uk = forms.CharField(label="Alt малого фото", max_length=200, required=False)
    col_alt_small_en = forms.CharField(label="Alt малого фото (EN)", max_length=200, required=False)
    col_alt_small_fr = forms.CharField(label="Alt малого фото (FR)", max_length=200, required=False)
    col_addons = forms.ModelMultipleChoiceField(
        label="Доповнити сет",
        queryset=Product.objects.none(),
        required=False,
    )

    def _bind_collection_fields(self):
        from src.catalog.admin_product_form import FilterSelect2MultipleWidget

        collection = collection_of(self.instance)
        self.fields["col_addons"].widget = FilterSelect2MultipleWidget()
        addons = Product.objects.filter(is_active=True).order_by("name_uk", "pk")
        if self.instance.pk:
            addons = addons.exclude(pk=self.instance.pk)
        self.fields["col_addons"].queryset = addons
        self.fields["col_addons"].label_from_instance = lambda obj: obj.name_uk
        for name, field in self.fields.items():
            if name.startswith("col_"):
                apply_hints(field, name, COL_HINTS)
        if collection is None:
            return
        self.fields["col_page"].initial = collection.is_active
        self.fields["col_addons"].initial = list(collection.addons.values_list("pk", flat=True))
        for name in (
            "label_uk",
            "label_en",
            "label_fr",
            "text_uk",
            "text_en",
            "text_fr",
            "story_uk",
            "story_en",
            "story_fr",
            "box_items_uk",
            "box_items_en",
            "box_items_fr",
            "alt_large_uk",
            "alt_large_en",
            "alt_large_fr",
            "alt_small_uk",
            "alt_small_en",
            "alt_small_fr",
        ):
            self.fields[f"col_{name}"].initial = getattr(collection, name)
        self.fields["col_image_large"].initial = collection.image_large
        self.fields["col_image_small"].initial = collection.image_small

    def _save_collection_addons(self):
        collection = collection_of(self.instance)
        if collection is None or "col_addons" not in self.cleaned_data:
            return
        collection.addons.set(self.cleaned_data["col_addons"])


class ProductCollectionPhotoInline(GestiaTabularInline):
    model = HomeCollectionImage
    fk_name = "product"
    extra = 0
    tab = True
    verbose_name = "Фото"
    verbose_name_plural = "Галерея колекції"
    ordering_field = "sort"
    hide_ordering_field = True
    fields = ("image", "alt_uk", "alt_en", "alt_fr", "sort")


def sync_product_collection(product, data):
    current = collection_of(product)
    if not data.get("col_page"):
        if current is not None and current.is_active:
            HomeCollection.objects.filter(pk=current.pk).update(is_active=False)
        return current
    if current is None:
        current = HomeCollection(product=product, slug=_collection_slug(product))
    current.is_active = True
    current.product = product
    current.category_id = product.category_id
    current.title_uk = product.name_uk
    current.title_en = product.name_en
    current.title_fr = product.name_fr
    current.seo_title_uk = product.seo_title_uk
    current.seo_title_en = product.seo_title_en
    current.seo_title_fr = product.seo_title_fr
    current.seo_description_uk = product.seo_description_uk
    current.seo_description_en = product.seo_description_en
    current.seo_description_fr = product.seo_description_fr
    current.label_uk = data.get("col_label_uk") or "Колекція"
    current.label_en = data.get("col_label_en") or ""
    current.label_fr = data.get("col_label_fr") or ""
    current.text_uk = data.get("col_text_uk") or ""
    current.text_en = data.get("col_text_en") or ""
    current.text_fr = data.get("col_text_fr") or ""
    current.story_uk = data.get("col_story_uk") or ""
    current.story_en = data.get("col_story_en") or ""
    current.story_fr = data.get("col_story_fr") or ""
    current.box_items_uk = data.get("col_box_items_uk") or ""
    current.box_items_en = data.get("col_box_items_en") or ""
    current.box_items_fr = data.get("col_box_items_fr") or ""
    current.alt_large_uk = data.get("col_alt_large_uk") or ""
    current.alt_large_en = data.get("col_alt_large_en") or ""
    current.alt_large_fr = data.get("col_alt_large_fr") or ""
    current.alt_small_uk = data.get("col_alt_small_uk") or ""
    current.alt_small_en = data.get("col_alt_small_en") or ""
    current.alt_small_fr = data.get("col_alt_small_fr") or ""
    _assign_image(current, "image_large", data.get("col_image_large"))
    _assign_image(current, "image_small", data.get("col_image_small"))
    if current.block_id is None:
        block, _created = HomeBlock.objects.get_or_create(
            key=HomeBlock.Key.COLLECTIONS,
            defaults={
                "sort": 2,
                "title_uk": "Різдвяна колекція святкових боксів",
                "link_uk": "Традиції починаються зі столу",
                "cta_uk": "Дізнатись детальніше",
            },
        )
        current.block = block
    current.save()
    return current


def bind_collection_photos(product, formset):
    collection = collection_of(product)
    instances = formset.save(commit=False)
    for row in instances:
        row.product = product
        if collection is None:
            continue
        row.collection = collection
        row.save()
    for row in formset.deleted_objects:
        row.delete()
    formset.save_m2m()


def _assign_image(collection, field, value):
    if value is False:
        image = getattr(collection, field)
        if image:
            image.delete(save=False)
        setattr(collection, field, "")
        return
    if value:
        setattr(collection, field, value)


def _collection_slug(product):
    slug = product.slug or f"product-{product.pk}"
    taken = HomeCollection.objects.filter(slug=slug)
    if not taken.exists():
        return slug
    return f"{slug}-{product.pk}"
