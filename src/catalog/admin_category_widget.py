from django import forms
from django.db.models import Prefetch

from src.catalog.category_nav import HIDDEN_SLUGS
from src.catalog.models import Category

EMPTY_LABEL = "Оберіть категорію"


def picker_tree():
    children = Prefetch(
        "children",
        queryset=Category.objects.exclude(slug__in=HIDDEN_SLUGS).order_by("sort", "name_uk", "id"),
    )
    roots = (
        Category.objects.filter(parent__isnull=True)
        .exclude(slug__in=HIDDEN_SLUGS)
        .prefetch_related(children)
        .order_by("sort", "name_uk", "id")
    )
    tree = []
    for root in roots:
        tree.append(
            {
                "id": root.pk,
                "label": root.name_uk,
                "children": [
                    {"id": child.pk, "label": child.name_uk} for child in root.children.all()
                ],
            }
        )
    return tree


def picker_label(value, tree=None):
    if value in (None, ""):
        return EMPTY_LABEL
    selected = str(value)
    for section in tree if tree is not None else picker_tree():
        if str(section["id"]) == selected:
            return section["label"]
        for child in section["children"]:
            if str(child["id"]) == selected:
                return f"{section['label']} → {child['label']}"
    return EMPTY_LABEL


def visible_category_qs():
    return Category.objects.exclude(slug__in=HIDDEN_SLUGS).select_related("parent")


class CategoryPickerWidget(forms.Widget):
    template_name = "admin/widgets/category_picker.html"

    class Media:
        css = {"all": ("css/admin/category_picker.css",)}
        js = ("js/admin/category_picker.js",)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        tree = picker_tree()
        context["widget"]["tree"] = tree
        context["widget"]["selected_label"] = picker_label(value, tree)
        return context
