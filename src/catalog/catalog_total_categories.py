"""Категорії вітрини для align_catalog_total."""

from src.catalog.catalog_total_data import (
    ADDON_CATEGORY_SLUG,
    BOXES_CATEGORY_SLUG,
    HIDDEN_CATEGORY_SLUG,
    STOREFRONT_CATEGORIES,
)
from src.catalog.models import Category


def _set_fields(obj, values, log, label):
    if not values:
        return
    for field, value in values.items():
        setattr(obj, field, value)
    obj.save(update_fields=list(values))
    log.change(f"UPDATED {label} {values}")


def ensure_hidden_category(log):
    category, created = Category.objects.get_or_create(
        slug=HIDDEN_CATEGORY_SLUG,
        defaults={
            "name_uk": "Доповнення колекцій",
            "is_active": False,
            "sort": 99,
        },
    )
    if created:
        log.change(f"CREATED Category {category.slug}")
    elif category.is_active:
        category.is_active = False
        category.save(update_fields=["is_active"])
        log.change(f"UPDATED Category {category.slug} is_active=False")
    return category


def ensure_storefront_categories(log):
    by_slug = {}
    for spec in STOREFRONT_CATEGORIES:
        defaults = {
            "name_uk": spec["name_uk"],
            "name_en": spec["name_en"],
            "name_fr": spec["name_fr"],
            "sort": spec["sort"],
            "is_active": spec["is_active"],
        }
        category, created = Category.objects.get_or_create(slug=spec["slug"], defaults=defaults)
        if created:
            log.change(f"CREATED Category {category.slug}")
        else:
            values = {
                field: value
                for field, value in defaults.items()
                if getattr(category, field) != value
            }
            _set_fields(category, values, log, f"Category {category.slug}")
        by_slug[spec["slug"]] = category
    for spec in STOREFRONT_CATEGORIES:
        parent_slug = spec["parent"]
        category = by_slug[spec["slug"]]
        parent = by_slug.get(parent_slug)
        parent_id = parent.pk if parent is not None else None
        if category.parent_id != parent_id:
            category.parent = parent
            category.save(update_fields=["parent"])
            log.change(f"UPDATED Category {category.slug} parent={parent_slug}")
    ensure_hidden_category(log)
    return by_slug[BOXES_CATEGORY_SLUG]


def category_for_addon(spec, log):
    slug = ADDON_CATEGORY_SLUG.get(spec["sku"], HIDDEN_CATEGORY_SLUG)
    category = Category.objects.filter(slug=slug).first()
    if category is not None:
        return category
    return ensure_hidden_category(log)
