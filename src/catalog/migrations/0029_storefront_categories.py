from django.db import migrations

HIDDEN = "kolektsiini-dodatky"
BOXES = "svyatkovi-boksy"
ACCESSORIES = "stolovi-aksesuary"
OLD_SLUGS = (
    "nova-katehoriia",
    "rizdvyani-boksy",
    "interierni-kompozytsii",
    "serviruvannia",
    "vazy-ta-kashpo",
    "svichky",
    "podarunkovi-sety",
)
STOREFRONT = (
    (BOXES, "Святкові бокси", "Festive boxes", "Coffrets de fête", None, 1),
    (ACCESSORIES, "Столові аксесуари", "Table accessories", "Accessoires de table", None, 2),
    ("pidsvichnyky", "Підсвічники", "Candle holders", "Bougeoirs", ACCESSORIES, 1),
    ("servetky", "Серветки", "Napkins", "Serviettes", ACCESSORIES, 2),
    ("kiltsia", "Кільця для серветок", "Napkin rings", "Ronds de serviette", ACCESSORIES, 3),
)
ADDON_SLUGS = {
    "ADD-DIDUKH": HIDDEN,
    "ADD-HOLDERS": "pidsvichnyky",
    "ADD-HOLDERS-2": "pidsvichnyky",
    "ADD-HOLDERS-EXTRA": "pidsvichnyky",
    "ADD-NAPKIN": "servetky",
    "ADD-NAPKIN-PLAID": "servetky",
    "ADD-RINGS": "kiltsia",
    "ADD-RINGS-GOLD": "kiltsia",
}


def _upsert(Category, slug, name_uk, name_en, name_fr, sort, is_active=True):
    category = Category.objects.filter(slug=slug).first()
    values = {
        "name_uk": name_uk,
        "name_en": name_en,
        "name_fr": name_fr,
        "sort": sort,
        "is_active": is_active,
    }
    if category is None:
        return Category.objects.create(slug=slug, **values)
    for field, value in values.items():
        setattr(category, field, value)
    category.save(update_fields=list(values))
    return category


def forwards(apps, schema_editor):
    del schema_editor
    Category = apps.get_model("catalog", "Category")
    Product = apps.get_model("catalog", "Product")
    HomeCollection = apps.get_model("content", "HomeCollection")
    MenuGroupItem = apps.get_model("content", "MenuGroupItem")
    HomeCategorySlot = apps.get_model("content", "HomeCategorySlot")

    hidden = _upsert(
        Category, HIDDEN, "Доповнення колекцій", "", "Compléments de collections", 99, False
    )
    by_slug = {HIDDEN: hidden}
    for slug, name_uk, name_en, name_fr, _parent, sort in STOREFRONT:
        by_slug[slug] = _upsert(Category, slug, name_uk, name_en, name_fr, sort, True)
    for slug, _name_uk, _name_en, _name_fr, parent_slug, _sort in STOREFRONT:
        category = by_slug[slug]
        parent = by_slug.get(parent_slug)
        parent_id = parent.pk if parent is not None else None
        if category.parent_id != parent_id:
            category.parent_id = parent_id
            category.save(update_fields=["parent"])

    boxes_id = by_slug[BOXES].pk
    for product in Product.objects.all():
        target = None
        if product.sku in ADDON_SLUGS:
            target = by_slug[ADDON_SLUGS[product.sku]].pk
        elif (product.sku or "").startswith("COL-") or (product.sku or "").startswith("GH-"):
            target = boxes_id
        elif product.sku == "TL-0012":
            target = boxes_id
        if target is not None and product.category_id != target:
            product.category_id = target
            product.save(update_fields=["category"])

    for collection in HomeCollection.objects.all():
        if collection.product_id:
            product = Product.objects.filter(pk=collection.product_id).first()
            if product is not None and collection.category_id != product.category_id:
                collection.category_id = product.category_id
                collection.save(update_fields=["category"])

    old_ids = list(Category.objects.filter(slug__in=OLD_SLUGS).values_list("pk", flat=True))
    if old_ids:
        Product.objects.filter(category_id__in=old_ids).update(category_id=boxes_id)
        HomeCollection.objects.filter(category_id__in=old_ids).update(category_id=boxes_id)
        MenuGroupItem.objects.filter(category_id__in=old_ids).update(category_id=None)
        HomeCategorySlot.objects.filter(category_id__in=old_ids).delete()
        Category.objects.filter(pk__in=old_ids).delete()


def backwards(apps, schema_editor):
    del apps, schema_editor


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0028_catalogcell_is_active"),
        ("content", "0069_homecollectionimage_product"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
