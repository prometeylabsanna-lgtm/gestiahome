"""Категорії керують шапкою, фільтром каталогу і підвалом."""

from types import SimpleNamespace

from django.db.models import Q

HIDDEN_SLUGS = frozenset({"kolektsiini-dodatky"})


class NavItem:
    def __init__(self, label, href):
        self.label = label
        self._href = href

    def get_href(self):
        return self._href


class NavGroup:
    def __init__(self, pk, title, open_by_default, items):
        self.pk = pk
        self.title = title
        self.open_by_default = open_by_default
        self.active_items = items


def quoted_label(name):
    text = " ".join((name or "").split())
    if text.startswith("«") and text.endswith("»"):
        return text
    return f"«{text}»" if text else text


def storefront_roots():
    from src.catalog.models import Category

    return list(
        Category.objects.filter(parent__isnull=True, is_active=True)
        .exclude(slug__in=HIDDEN_SLUGS)
        .prefetch_related("children")
        .order_by("sort", "name_uk", "id")
    )


def _child_categories(category):
    children = list(getattr(category, "children", category.children).all())
    return [child for child in children if child.is_active]


def _collection_rows(category):
    from src.content.models import HomeCollection

    return list(
        HomeCollection.objects.filter(
            is_active=True,
            product__category_id=category.pk,
        )
        .exclude(Q(slug="") | Q(slug__isnull=True))
        .select_related("product")
        .order_by("sort", "id")
    )


def category_visible(category):
    if _child_categories(category):
        return True
    if _collection_rows(category):
        return True
    return category.has_public_products


def _nav_items(category):
    children = _child_categories(category)
    if children:
        return [NavItem(child.name, child.get_absolute_url()) for child in children]
    collections = _collection_rows(category)
    if collections:
        return [
            NavItem(quoted_label(row.title), row.get_absolute_url())
            for row in collections
        ]
    if category.has_public_products:
        return [NavItem(category.name, category.get_absolute_url())]
    return []


def menu_groups():
    groups = []
    first = True
    for category in storefront_roots():
        if not category_visible(category):
            continue
        groups.append(
            NavGroup(
                pk=category.pk,
                title=category.name,
                open_by_default=first,
                items=_nav_items(category),
            )
        )
        first = False
    return groups


def menu_facets():
    facets = []
    for category in storefront_roots():
        if not category_visible(category):
            continue
        children = []
        nested = _child_categories(category)
        if nested:
            children = [{"key": child.slug, "label": child.name} for child in nested]
        else:
            children = [
                {"key": row.slug, "label": quoted_label(row.title)}
                for row in _collection_rows(category)
            ]
        facets.append({"key": category.slug, "label": category.name, "children": children})
    return facets


def known_menu_keys():
    from src.catalog.models import Category
    from src.content.models import HomeCollection

    keys = set(
        Category.objects.exclude(slug__in=HIDDEN_SLUGS).values_list("slug", flat=True)
    )
    keys.update(
        HomeCollection.objects.exclude(Q(slug="") | Q(slug__isnull=True)).values_list(
            "slug", flat=True
        )
    )
    return keys


def product_ids_for_menu(keys):
    from src.catalog.models import Category, Product
    from src.catalog.selectors import category_scope
    from src.content.models import HomeCollection

    wanted = []
    for key in [value for value in keys if value]:
        category = Category.objects.filter(slug=key).exclude(slug__in=HIDDEN_SLUGS).first()
        if category is not None:
            wanted.extend(
                Product.objects.filter(category_id__in=category_scope(category)).values_list(
                    "pk", flat=True
                )
            )
            continue
        collection = (
            HomeCollection.objects.filter(slug=key)
            .exclude(Q(slug="") | Q(slug__isnull=True))
            .only("product_id")
            .first()
        )
        if collection is not None and collection.product_id:
            wanted.append(collection.product_id)
    return list(dict.fromkeys(wanted))


def accessory_crumb(product):
    from src.catalog.menu_filters import catalog_href

    category = getattr(product, "category", None)
    if category is None or category.slug in HIDDEN_SLUGS:
        return None
    parent = category.parent
    if parent is None or parent.slug in HIDDEN_SLUGS:
        return None
    return {
        "title": parent.name,
        "url": catalog_href(parent.slug),
        "label": category.name,
    }


def collection_crumb(collection):
    from src.catalog.menu_filters import catalog_href

    product = getattr(collection, "product", None)
    category = getattr(product, "category", None) if product is not None else None
    if category is None:
        category = getattr(collection, "category", None)
    if category is None or category.slug in HIDDEN_SLUGS:
        return None
    root = category.parent or category
    if root.slug in HIDDEN_SLUGS:
        return None
    return {
        "group": SimpleNamespace(title=root.name),
        "url": catalog_href(root.slug),
        "label": quoted_label(collection.title),
    }


MENU_CARD_LIMIT = 3


def menu_cards():
    """Три живі колекції в мегаменю: фото, назва, ціна."""
    from src.catalog.storefront import prefetch_public_collections
    from src.content.models import HomeCollection

    rows = (
        HomeCollection.objects.filter(
            is_active=True,
            product__is_active=True,
            product__is_coming_soon=False,
        )
        .exclude(Q(slug="") | Q(slug__isnull=True))
        .select_related("product")
        .prefetch_related(
            "product__images",
            prefetch_public_collections("product__home_collections_as_main"),
        )
        .order_by("sort", "id")[:MENU_CARD_LIMIT]
    )
    return [row.product for row in rows if row.product_id]
