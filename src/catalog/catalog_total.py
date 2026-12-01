"""Ідемпотентне вирівнювання каталогу за фінальними текстами. Медіафайли не чіпає."""

from decimal import Decimal

from django.db.models import ImageField

from src.catalog.catalog_total_categories import category_for_addon, ensure_storefront_categories
from src.catalog.catalog_total_data import (
    ADDONS,
    BOXES,
    CARD_LABEL,
    KEEP_SKUS,
    MENU_GROUP_UK,
    SEO_FIELDS,
    STOCK_QTY,
)
from src.catalog.models import CatalogCell, Product
from src.commerce.models import OrderItem
from src.content.models import HomeBlock, HomeCollection
from src.content.models_menu import MenuGroup, MenuGroupItem
from src.core.html_sanitize import sanitize_rich_html
from src.core.slug import unique_slug

LONG_FIELDS = frozenset(
    {
        "description_uk",
        "description_en",
        "description_fr",
        "text_uk",
        "text_en",
        "text_fr",
        "story_uk",
        "story_en",
        "story_fr",
        "box_items_uk",
        "box_items_en",
        "box_items_fr",
    }
)
RICH_FIELDS = frozenset(
    {
        "description_uk",
        "description_en",
        "description_fr",
        "text_uk",
        "text_en",
        "text_fr",
        "story_uk",
        "story_en",
        "story_fr",
    }
)


class _Log:
    def __init__(self, writer):
        self.writer = writer
        self.count = 0

    def change(self, line):
        self.count += 1
        self.writer.write(line)

    def info(self, line):
        self.writer.write(line)


def _money(value):
    return Decimal(value).quantize(Decimal("0.01"))


def _file_name(obj, field):
    value = getattr(obj, field)
    name = getattr(value, "name", "")
    return name or ""


def _blank_copy():
    values = {field: "" for field in SEO_FIELDS}
    values.update(
        {
            "menu_name_uk": "",
            "menu_name_en": "",
            "menu_name_fr": "",
            "description_uk": "",
            "description_en": "",
            "description_fr": "",
            "name_en": "",
            "name_fr": "",
        }
    )
    return values


def _apply(obj, values, log, label):
    changed = []
    image_names = {field.name for field in obj._meta.concrete_fields if isinstance(field, ImageField)}
    for field, raw in values.items():
        if field in RICH_FIELDS and isinstance(raw, str):
            # pre_save канонізує U+00A0 у &nbsp;. Пишемо вже цю форму, інакше кожен запуск міняє поле.
            new = sanitize_rich_html(raw)
        else:
            new = raw
        if field in image_names:
            old = _file_name(obj, field)
            new_name = raw or ""
            if old == new_name:
                continue
            setattr(obj, field, new_name)
            changed.append(f"{field}: {old!r} -> {new_name!r}")
            continue
        old = getattr(obj, field)
        if isinstance(new, Decimal):
            if _money(old) == _money(new):
                continue
        elif old == new:
            continue
        setattr(obj, field, new)
        if field in LONG_FIELDS:
            changed.append(f"{field}: changed")
        else:
            changed.append(f"{field}: {old!r} -> {new!r}")
    if not changed:
        return False
    obj.save(update_fields=[name.split(":", 1)[0] for name in changed])
    log.change(f"UPDATED {label} " + "; ".join(changed))
    return True


def _slug_for_create(model, slug, source):
    if slug and not model.objects.filter(slug=slug).exists():
        return slug
    return unique_slug(model, source or slug or "item")


def _find(model, field, primary, legacy):
    found = model.objects.filter(**{field: primary}).first()
    if found is not None:
        return found
    for key in legacy:
        found = model.objects.filter(**{field: key}).first()
        if found is not None:
            return found
    return None


def _collections_block(log):
    block, created = HomeBlock.objects.get_or_create(
        key=HomeBlock.Key.COLLECTIONS,
        defaults={"sort": 2},
    )
    if created:
        log.change("CREATED HomeBlock collections")
    return block


def _product_values(spec, *, description):
    values = _blank_copy()
    values.update(
        {
            "name_uk": spec["name_uk"],
            "price_uah": _money(spec["price_uah"]),
            "price_eur": _money(spec["price_eur"]),
            "is_active": True,
            "is_coming_soon": False,
            "is_popular": False,
            "stock_qty": STOCK_QTY,
            "stock_status": Product.Stock.IN_STOCK,
            "description_uk": description,
            "description_en": "",
            "description_fr": "",
            "name_en": spec.get("name_en", ""),
            "name_fr": spec.get("name_fr", ""),
        }
    )
    return values


def _upsert_addon(spec, category, log):
    values = _product_values(spec, description="")
    product = Product.objects.filter(sku=spec["sku"]).first()
    if product is None:
        product = Product(
            sku=spec["sku"],
            slug=_slug_for_create(Product, spec["slug"], spec["name_uk"]),
            category=category,
            sort=220,
            **values,
        )
        product.save()
        log.change(
            f"CREATED Product {product.sku} name={product.name_uk!r} "
            f"price_uah={product.price_uah} price_eur={product.price_eur}"
        )
        return product
    if product.category_id != category.pk:
        values["category"] = category
    _apply(product, values, log, f"Product {product.sku}")
    return product


def _upsert_box(spec, category, log):
    values = _blank_copy()
    values.update(
        {
            "name_uk": spec["name_uk"],
            "is_active": True,
            "is_coming_soon": spec["is_coming_soon"],
            "is_popular": spec["is_popular"],
            "sort": spec["sort"],
            "stock_qty": STOCK_QTY,
            "stock_status": Product.Stock.IN_STOCK,
            "description_uk": spec.get("story_uk", spec["text_uk"]),
            "description_en": spec.get("story_en", spec["text_en"]),
            "description_fr": spec.get("story_fr", spec["text_fr"]),
            "name_en": spec["name_en"],
            "name_fr": spec["name_fr"],
        }
    )
    if spec["price_uah"] is not None:
        values["price_uah"] = _money(spec["price_uah"])
        values["price_eur"] = _money(spec["price_eur"])
    product = _find(Product, "sku", spec["sku"], spec.get("legacy_skus", ()))
    if product is None:
        if spec["price_uah"] is None:
            values["price_uah"] = Decimal("0.00")
            values["price_eur"] = Decimal("0.00")
        product = Product(
            sku=spec["sku"],
            slug=_slug_for_create(Product, spec["slug"], spec["name_uk"]),
            category=category,
            **{key: value for key, value in values.items() if key != "category"},
        )
        product.save()
        log.change(
            f"CREATED Product {product.sku} name={product.name_uk!r} "
            f"price_uah={product.price_uah} price_eur={product.price_eur}"
        )
        return product
    values["sku"] = spec["sku"]
    values["slug"] = spec["slug"]
    if product.category_id != category.pk:
        values["category"] = category
    _apply(product, values, log, f"Product {product.sku}")
    return product


def _collection_values(spec):
    label_uk, label_en, label_fr = CARD_LABEL
    values = {field: "" for field in SEO_FIELDS}
    values.update(
        {
            "title_uk": spec["name_uk"],
            "text_uk": spec["text_uk"],
            "text_en": spec["text_en"],
            "text_fr": spec["text_fr"],
            "story_uk": spec.get("story_uk", spec["text_uk"]),
            "story_en": spec.get("story_en", spec["text_en"]),
            "story_fr": spec.get("story_fr", spec["text_fr"]),
            "box_items_uk": spec.get("box_items_uk", ""),
            "box_items_en": spec.get("box_items_en", ""),
            "box_items_fr": spec.get("box_items_fr", ""),
            "label_uk": label_uk,
            "label_en": label_en,
            "label_fr": label_fr,
            "title_en": spec["name_en"],
            "title_fr": spec["name_fr"],
            "is_active": True,
            "sort": spec["sort"],
        }
    )
    if spec["clear_collection_images"]:
        values["image_large"] = ""
        values["image_small"] = ""
    return values


def _set_addons(collection, addon_products, log):
    through = collection.addons.through
    current = list(
        through.objects.filter(homecollection_id=collection.pk)
        .order_by("id")
        .values_list("product_id", flat=True)
    )
    desired = [product.pk for product in addon_products]
    if current == desired:
        return
    through.objects.filter(homecollection_id=collection.pk).delete()
    if desired:
        through.objects.bulk_create(
            [
                through(homecollection_id=collection.pk, product_id=pk)
                for pk in desired
            ]
        )
    log.change(f"UPDATED HomeCollection {collection.slug} addons {current!r} -> {desired!r}")


def _upsert_collection(spec, product, block, addon_products, log):
    values = _collection_values(spec)
    collection = _find(HomeCollection, "slug", spec["slug"], spec.get("legacy_slugs", ()))
    if collection is None:
        collection = HomeCollection(
            slug=_slug_for_create(HomeCollection, spec["slug"], spec["name_uk"]),
            block=block,
            product=product,
            category=product.category,
            **values,
        )
        collection.save()
        log.change(f"CREATED HomeCollection {collection.slug} title={collection.title_uk!r}")
    else:
        values["slug"] = spec["slug"]
        if collection.block_id != block.pk:
            values["block"] = block
        if collection.product_id != product.pk:
            values["product"] = product
        if product.category_id and collection.category_id != product.category_id:
            values["category"] = product.category
        _apply(collection, values, log, f"HomeCollection {collection.slug}")
    _set_addons(collection, addon_products, log)
    return collection


def _hide_products(log):
    hidden = []
    queryset = Product.objects.filter(is_active=True).exclude(sku__in=KEEP_SKUS).order_by("sku")
    for product in queryset:
        hidden.append(
            f"{product.sku} name={product.name_uk!r} price_uah={product.price_uah} price_eur={product.price_eur}"
        )
        product.is_active = False
        product.save(update_fields=["is_active"])
        log.change(f"HIDDEN Product {hidden[-1]}")
    return hidden


def _hide_collections(log):
    hidden = []
    slugs = [box["slug"] for box in BOXES]
    queryset = HomeCollection.objects.filter(is_active=True).exclude(slug__in=slugs).order_by("sort", "id")
    for collection in queryset:
        hidden.append(f"{collection.slug} title={collection.title_uk!r}")
        collection.is_active = False
        collection.save(update_fields=["is_active"])
        log.change(f"HIDDEN HomeCollection {hidden[-1]}")
    return hidden


def _sync_menu(collections, log):
    group = MenuGroup.objects.filter(title_uk=MENU_GROUP_UK).order_by("sort", "id").first()
    if group is None:
        log.info(f"HOLD menu group {MENU_GROUP_UK!r} missing")
        return
    keep_ids = []
    for collection in collections:
        spec = next(box for box in BOXES if box["slug"] == collection.slug)
        rows = list(
            MenuGroupItem.objects.filter(group=group, collection=collection).order_by("id")
        )
        item = rows[0] if rows else None
        for extra in rows[1:]:
            if extra.is_active:
                extra.is_active = False
                extra.save(update_fields=["is_active"])
                log.change(f"HIDDEN MenuGroupItem duplicate {extra.pk} {collection.slug}")
        labels = {
            "label_uk": f"«{spec['name_uk']}»",
            "label_en": spec["name_en"],
            "label_fr": spec["name_fr"],
        }
        if item is None:
            item = MenuGroupItem(
                group=group,
                collection=collection,
                sort=spec["sort"],
                is_active=True,
                label_uk=labels.get("label_uk", f"«{spec['name_uk']}»"),
                label_en=labels.get("label_en", ""),
                label_fr=labels.get("label_fr", ""),
            )
            item.save()
            log.change(f"CREATED MenuGroupItem {collection.slug} sort={spec['sort']}")
        else:
            values = {"sort": spec["sort"], "is_active": True}
            values.update(labels)
            _apply(item, values, log, f"MenuGroupItem {collection.slug}")
        keep_ids.append(item.pk)
    stale = MenuGroupItem.objects.filter(group=group, is_active=True).exclude(pk__in=keep_ids)
    for item in stale:
        if item.collection_id is None:
            continue
        item.is_active = False
        item.save(update_fields=["is_active"])
        slug = item.collection.slug if item.collection_id else ""
        log.change(f"HIDDEN MenuGroupItem {item.pk} {slug} label={item.label_uk!r}")


def _sync_cells(products, log):
    surfaces = [choice for choice, _label in CatalogCell.Surface.choices]
    for surface in surfaces:
        cells = list(CatalogCell.objects.filter(surface=surface).order_by("sort", "band", "id"))
        next_sort = (cells[-1].sort if cells else 0) + 1
        template = cells[-1] if cells else None
        for index, product in enumerate(products):
            price = product.price_uah
            if index < len(cells):
                cell = cells[index]
                values = {"price_uah": price, "is_active": True}
                if cell.product_id != product.pk:
                    values["product"] = product
                if cell.label_uk or cell.label_en or cell.label_fr:
                    values["label_uk"] = ""
                    values["label_en"] = ""
                    values["label_fr"] = ""
                _apply(cell, values, log, f"CatalogCell {surface}:{cell.pk}")
                continue
            cell = CatalogCell(
                product=product,
                band=template.band if template is not None else 0,
                layout=template.layout if template is not None else CatalogCell.Layout.ROW,
                role=CatalogCell.Role.GRID,
                sort=next_sort,
                price_uah=price,
                surface=surface,
                slot=CatalogCell.Slot.TILE if surface in {CatalogCell.Surface.MOBILE, CatalogCell.Surface.PDP_MOBILE} else "",
                is_active=True,
            )
            cell.save()
            next_sort += 1
            log.change(f"CREATED CatalogCell {surface} sort={cell.sort} sku={product.sku}")
        for cell in cells[len(products) :]:
            if not cell.is_active:
                continue
            cell.is_active = False
            cell.save(update_fields=["is_active"])
            log.change(
                f"HIDDEN CatalogCell {surface}:{cell.pk} sku={cell.product.sku} price_uah={cell.price_uah}"
            )


def _notes(log):
    log.info(
        f"ORDER_ITEMS {OrderItem.objects.count()} snapshot=sku,name,qty,unit_price product_fk=no"
    )
    log.info("HOLD dytynstvo price left unchanged; storefront shows coming soon")
    for product in Product.objects.filter(sku__in=KEEP_SKUS).order_by("sku"):
        photos = []
        if product.card_image:
            photos.append(f"card={product.card_image.name}")
        for image in product.images.order_by("sort", "id"):
            if image.image:
                photos.append(f"image={image.image.name}")
            elif image.video:
                photos.append(f"video={image.video.name}")
        if photos:
            log.info(f"PHOTO {product.sku} " + " ".join(photos))
        else:
            log.info(f"HOLD no_photo {product.sku}")


def align_catalog(writer):
    log = _Log(writer)
    category = ensure_storefront_categories(log)
    block = _collections_block(log)
    addons = {spec["sku"]: _upsert_addon(spec, category_for_addon(spec, log), log) for spec in ADDONS}
    boxes = []
    collections = []
    for spec in BOXES:
        product = _upsert_box(spec, category, log)
        boxes.append(product)
        addon_products = [addons[sku] for sku in spec["addons"]]
        collections.append(_upsert_collection(spec, product, block, addon_products, log))
    _hide_products(log)
    _hide_collections(log)
    _sync_menu(collections, log)
    _sync_cells(boxes, log)
    _notes(log)
    writer.write(f"CHANGES {log.count}")
    return log.count
