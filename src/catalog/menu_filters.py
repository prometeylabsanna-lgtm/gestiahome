"""Фільтр каталогу повторює категорії з шапки."""

from django.urls import reverse

from src.catalog.category_nav import (
    accessory_crumb,
    known_menu_keys,
    menu_facets,
    product_ids_for_menu,
)

GROUP_KEYS = {
    "Святкові бокси": "svyatkovi-boksy",
    "Столові аксесуари": "stolovi-aksesuary",
}

ACCESSORY_KEYS = {
    "Підсвічники": "pidsvichnyky",
    "Серветки": "servetky",
    "Кільця для серветок": "kiltsia",
}

ACCESSORY_SKUS = {
    "pidsvichnyky": ("ADD-HOLDERS", "ADD-HOLDERS-2", "ADD-HOLDERS-EXTRA"),
    "servetky": ("ADD-NAPKIN", "ADD-NAPKIN-PLAID"),
    "kiltsia": ("ADD-RINGS", "ADD-RINGS-GOLD"),
}


def group_key(group):
    title = getattr(group, "title_uk", None) or getattr(group, "title", "")
    return GROUP_KEYS.get(title, "")


def catalog_href(key):
    if not key:
        return reverse("catalog")
    return f"{reverse('catalog')}?menu={key}"


__all__ = (
    "ACCESSORY_KEYS",
    "ACCESSORY_SKUS",
    "GROUP_KEYS",
    "accessory_crumb",
    "catalog_href",
    "group_key",
    "known_menu_keys",
    "menu_facets",
    "product_ids_for_menu",
)
