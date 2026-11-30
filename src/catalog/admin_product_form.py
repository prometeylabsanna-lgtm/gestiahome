"""Форма товару: окреме поле на кожну групу фільтрів."""

from django import forms
from unfold.widgets import UnfoldAdminSelect2MultipleWidget

from src.catalog.admin_category_widget import CategoryPickerWidget, visible_category_qs
from src.catalog.admin_product_collection import ProductCollectionFields
from src.catalog.models import Product, ProductAttributeGroup

ATTR_PREFIX = "attr_group_"


class FilterSelect2MultipleWidget(UnfoldAdminSelect2MultipleWidget):
    """Select2 з локальними option, без Django autocomplete AJAX."""

    def __init__(self, attrs=None, choices=()):
        super().__init__(attrs, choices)
        css = [c for c in (self.attrs.get("class") or "").split() if c != "admin-autocomplete"]
        self.attrs["class"] = " ".join(css)


class ProductAdminForm(ProductCollectionFields, forms.ModelForm):
    class Meta:
        model = Product
        exclude = ("filter_attrs", "slug", "card_image", "video", "poster", "media_kind")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._bind_collection_fields()
        self._bind_category_picker()
        selected = set()
        if self.instance.pk:
            selected = set(self.instance.filter_attrs.values_list("pk", flat=True))
        for group in ProductAttributeGroup.objects.prefetch_related("values").order_by("name_uk", "pk"):
            name = f"{ATTR_PREFIX}{group.pk}"
            qs = group.values.order_by("sort", "name_uk")
            field = forms.ModelMultipleChoiceField(
                label=group.name_uk,
                queryset=qs,
                required=False,
                widget=FilterSelect2MultipleWidget,
            )
            field.label_from_instance = lambda obj: obj.name_uk
            field.initial = [pk for pk in selected if qs.filter(pk=pk).exists()]
            self.fields[name] = field

    def _bind_category_picker(self):
        field = self.fields.get("category")
        if field is None:
            return
        field.queryset = visible_category_qs()
        picker = CategoryPickerWidget()
        wrapper = field.widget
        if getattr(wrapper, "widget", None) is not None:
            wrapper.widget = picker
        else:
            field.widget = picker

    def save(self, commit=True):
        obj = super().save(commit=commit)
        chosen = []
        for name, value in self.cleaned_data.items():
            if name.startswith(ATTR_PREFIX) and value is not None:
                chosen.extend(list(value))
        if commit:
            obj.filter_attrs.set(chosen)
        else:
            self._pending_attrs = chosen
        return obj

    def save_m2m(self):
        super().save_m2m()
        pending = getattr(self, "_pending_attrs", None)
        if pending is not None:
            self.instance.filter_attrs.set(pending)
        self._save_collection_addons()


def filter_field_names():
    return [f"{ATTR_PREFIX}{pk}" for pk in ProductAttributeGroup.objects.order_by("name_uk", "pk").values_list("pk", flat=True)]
