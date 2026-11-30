from django.contrib import admin
from django.http import HttpResponseRedirect
from django.urls import reverse

from src.content.models_menu import MenuGroup, MenuGroupItem
from src.core.admin_base import GestiaModelAdmin, GestiaTabularInline
from src.core.admin_hints import MENU_ITEM_HINTS, apply_hints
from src.core.admin_lang import language_tabs


class MenuGroupItemInline(GestiaTabularInline):
    model = MenuGroupItem
    extra = 0
    tab = True
    verbose_name = "Пункт"
    verbose_name_plural = "Пункти"
    ordering_field = "sort"
    hide_ordering_field = True
    autocomplete_fields = ("collection", "category")
    fields = (
        "is_active",
        "sort",
        "label_uk",
        "label_en",
        "collection",
        "category",
    )

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        formfield = super().formfield_for_dbfield(db_field, request, **kwargs)
        return apply_hints(formfield, db_field.name, MENU_ITEM_HINTS)


@admin.register(MenuGroup)
class MenuGroupAdmin(GestiaModelAdmin):
    list_display = ("title_uk", "is_active", "open_by_default", "sort")
    list_filter = ("is_active", "open_by_default")
    search_fields = ("title_uk", "title_en")
    ordering = ("sort", "id")
    inlines = (MenuGroupItemInline,)
    fieldsets = language_tabs(
        uk_fields=("is_active", "open_by_default", "sort", "title_uk"),
        en_fields=("title_en",),
    )

    def has_module_permission(self, request):
        return False

    def has_add_permission(self, request):
        return False

    def changelist_view(self, request, extra_context=None):
        return HttpResponseRedirect(reverse("admin:catalog_category_changelist"))

    def change_view(self, request, object_id, form_url="", extra_context=None):
        return HttpResponseRedirect(reverse("admin:catalog_category_changelist"))

    def add_view(self, request, form_url="", extra_context=None):
        return HttpResponseRedirect(reverse("admin:catalog_category_changelist"))
