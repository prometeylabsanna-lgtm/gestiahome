from django import forms
from django.contrib import admin
from django.http import HttpResponseRedirect
from django.urls import reverse

from src.catalog.admin_filters import CatalogBooleanFilter, CatalogRelatedFilter
from src.catalog.category_nav import HIDDEN_SLUGS
from src.catalog.models import Category
from src.catalog.proxies import Subcategory
from src.core.admin_actions import CATEGORY_ACTIONS
from src.core.admin_base import GestiaModelAdmin
from src.core.admin_hints import CATEGORY_HINTS, apply_hints
from src.core.admin_lang import language_tabs
from src.core.admin_slug import SlugAdminMixin

HIDDEN_CATEGORY_SLUGS = tuple(HIDDEN_SLUGS)


def _visible(qs):
    return qs.exclude(slug__in=HIDDEN_CATEGORY_SLUGS)


def _sections():
    return _visible(Category.objects.filter(parent__isnull=True))


def _is_autocomplete(request):
    match = getattr(request, "resolver_match", None)
    name = str(getattr(match, "url_name", None) or "")
    return name == "autocomplete" or name.endswith("_autocomplete")


class _CategoryLevelAdmin(SlugAdminMixin, GestiaModelAdmin):
    exclude = ("image", "video", "poster", "media_kind", "menu_featured")
    list_display_links = ("name_uk",)
    list_filter = (("is_active", CatalogBooleanFilter),)
    list_filter_options = {"is_active": {"horizontal": True, "label": "Активна"}}
    actions = CATEGORY_ACTIONS
    search_fields = ("name_uk", "name_en", "name_fr", "slug")
    ordering = ("sort", "name_uk")
    ordering_field = "sort"
    hide_ordering_field = True

    def get_queryset(self, request):
        return _visible(super().get_queryset(request))

    def save_model(self, request, obj, form, change):
        if not change:
            last = (
                Category.objects.filter(parent_id=obj.parent_id)
                .exclude(slug__in=HIDDEN_CATEGORY_SLUGS)
                .order_by("-sort")
                .values_list("sort", flat=True)
                .first()
            )
            obj.sort = (last or 0) + 1
        super().save_model(request, obj, form, change)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        obj = Category.objects.filter(pk=object_id).first()
        if obj is None or obj.slug in HIDDEN_SLUGS:
            return HttpResponseRedirect(reverse("admin:index"))
        target = _admin_for(obj)
        if target != self:
            return HttpResponseRedirect(
                reverse(f"admin:{target.opts.app_label}_{target.opts.model_name}_change", args=[obj.pk])
            )
        return super().change_view(request, object_id, form_url=form_url, extra_context=extra_context)

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        formfield = super().formfield_for_dbfield(db_field, request, **kwargs)
        return apply_hints(formfield, db_field.name, CATEGORY_HINTS)


@admin.register(Category)
class CategoryAdmin(_CategoryLevelAdmin):
    list_display = ("name_uk", "slug", "is_active")
    fieldsets = language_tabs(
        uk_fields=(
            "slug",
            "is_active",
            "name_uk",
            "seo_title_uk",
            "seo_description_uk",
        ),
        en_fields=("name_en", "seo_title_en", "seo_description_en"),
        uk_description=(
            "Перший рівень у меню «Каталог»: як «Святкові бокси» чи «Столові аксесуари». "
            "Якщо підкатегорій немає — всередині з’являться колекції товарів цього розділу. "
            "Чергу змінюйте перетягуванням рядків, потім Зберегти."
        ),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if _is_autocomplete(request):
            return qs.select_related("parent").order_by(
                "parent__sort", "parent_id", "sort", "name_uk"
            )
        return qs.filter(parent__isnull=True)

    def save_model(self, request, obj, form, change):
        obj.parent = None
        super().save_model(request, obj, form, change)


class SubcategoryForm(forms.ModelForm):
    class Meta:
        model = Subcategory
        exclude = ("image", "video", "poster", "media_kind", "menu_featured")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        parent = self.fields.get("parent")
        if parent is None:
            return
        parent.required = True
        parent.empty_label = None
        parent.queryset = _sections().order_by("sort", "name_uk")
        parent.label = "Розділ меню"

    def clean_parent(self):
        parent = self.cleaned_data.get("parent")
        if parent is None:
            raise forms.ValidationError("Оберіть розділ меню.")
        if parent.parent_id or parent.slug in HIDDEN_SLUGS:
            raise forms.ValidationError("Підкатегорію можна класти лише в розділ меню.")
        return parent


@admin.register(Subcategory)
class SubcategoryAdmin(_CategoryLevelAdmin):
    form = SubcategoryForm
    list_display = ("name_uk", "parent", "slug", "is_active")
    list_filter = (
        ("is_active", CatalogBooleanFilter),
        ("parent", CatalogRelatedFilter),
    )
    list_filter_options = {
        "is_active": {"horizontal": True, "label": "Активна"},
        "parent": {"horizontal": True, "label": "Розділ меню"},
    }
    fieldsets = language_tabs(
        uk_fields=(
            "parent",
            "slug",
            "is_active",
            "name_uk",
            "seo_title_uk",
            "seo_description_uk",
        ),
        en_fields=("name_en", "seo_title_en", "seo_description_en"),
        uk_description=(
            "Пункт всередині розділу меню: як «Серветки» в «Столових аксесуарах». "
            "Спочатку оберіть розділ. Чергу змінюйте перетягуванням рядків, потім Зберегти."
        ),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).filter(parent__isnull=False)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "parent":
            kwargs["queryset"] = _sections().order_by("sort", "name_uk")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


def _admin_for(obj):
    if obj.parent_id:
        return admin.site._registry[Subcategory]
    return admin.site._registry[Category]
