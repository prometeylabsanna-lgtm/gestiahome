from django.contrib import admin
from django.db import models
from django.utils.html import format_html
from unfold.admin import ModelAdmin, StackedInline, TabularInline
from unfold.widgets import UnfoldAdminImageFieldWidget

from src.core.admin_filters import HorizontalFiltersMixin
from src.core.uploads import PHOTO_HINT, annotate_form, annotate_upload

IMAGE_HELP = PHOTO_HINT
_PREVIEW_ORDER = ("image", "card_image", "logo")
_IMAGE_ACCEPT = (
    "image/jpeg,image/png,image/webp,image/heic,image/heif,"
    ".jpg,.jpeg,.png,.webp,.heic,.heif"
)


class AdminImagePreviewWidget(UnfoldAdminImageFieldWidget):
    template_name = "admin/widgets/gestia_image_preview.html"
    clear_checkbox_label = "Очистити"

    class Media:
        js = ("js/admin/image_preview.js",)

    def __init__(self, attrs=None):
        merged = dict(attrs or {})
        merged["accept"] = _IMAGE_ACCEPT
        super().__init__(attrs=merged)


class ImagePreviewMixin:
    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if isinstance(db_field, models.ImageField):
            kwargs["widget"] = AdminImagePreviewWidget
        formfield = super().formfield_for_dbfield(db_field, request, **kwargs)
        if isinstance(db_field, models.ImageField) and formfield is not None and not formfield.help_text:
            formfield.help_text = IMAGE_HELP
        return annotate_upload(db_field.name, formfield)

    def get_form(self, request, obj=None, change=False, **kwargs):
        form = super().get_form(request, obj, change=change, **kwargs)
        return annotate_form(form)


class GestiaModelAdmin(HorizontalFiltersMixin, ImagePreviewMixin, ModelAdmin):
    formfield_overrides = {
        models.ImageField: {"widget": AdminImagePreviewWidget},
    }

    def get_list_display(self, request):
        display = list(super().get_list_display(request))
        if _image_fields(self.model) and "image_thumb" not in display:
            display.insert(1 if display else 0, "image_thumb")
        return display

    @admin.display(description="Фото")
    def image_thumb(self, obj):
        url = preview_url(obj)
        if not url:
            return "—"
        return format_html('<img src="{}" alt="" class="gestia-admin-thumb">', url)


class GestiaTabularInline(ImagePreviewMixin, TabularInline):
    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        return annotate_form(formset)


class GestiaStackedInline(ImagePreviewMixin, StackedInline):
    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        return annotate_form(formset)


def preview_url(obj) -> str:
    names = _image_fields(type(obj))
    preferred = [name for name in _PREVIEW_ORDER if name in names]
    ordered = preferred + [name for name in names if name not in preferred]
    for name in ordered:
        file = getattr(obj, name, None)
        if not file:
            continue
        try:
            url = file.url
        except (ValueError, AttributeError):
            continue
        if url:
            return url
    return ""


def _image_fields(model) -> list[str]:
    return [field.name for field in model._meta.concrete_fields if isinstance(field, models.ImageField)]
