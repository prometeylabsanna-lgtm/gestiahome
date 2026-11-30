"""Ліміти ваги файлів в адмінці. Перевіряється лише новий upload."""

from django.core.exceptions import ValidationError
from django.forms import FileField, ImageField
from django.utils.html import format_html

IMAGE_MAX_BYTES = 12 * 1024 * 1024
VIDEO_MAX_BYTES = 100 * 1024 * 1024
FAVICON_MAX_BYTES = 1 * 1024 * 1024

PHOTO_HINT = (
    "До 12 МБ. JPG, JPEG, PNG, HEIC або WebP. "
    "Усе, крім WebP, після збереження стає WebP, довша сторона до 2560 px."
)
VIDEO_HINT = (
    "MP4 або WEBM, до 100 МБ. "
    "За одне збереження — до трьох таких відео, решту додайте після збереження."
)
FAVICON_HINT = "До 1 МБ. PNG, ICO або WebP."

IMAGE_TOO_BIG = "Зображення більше 12 МБ"
VIDEO_TOO_BIG = "Відео більше 100 МБ"
FAVICON_TOO_BIG = "Файл більше 1 МБ"

_SHORT = {
    "image": {
        "",
        "JPG або PNG.",
        "JPG або PNG, довша сторона до 2560 px.",
        PHOTO_HINT,
    },
    "video": {"", "MP4 або WEBM.", "MP4 або WEBM", VIDEO_HINT},
    "favicon": {"", FAVICON_HINT},
}


class UploadSizeValidator:
    def __init__(self, max_bytes, message):
        self.max_bytes = max_bytes
        self.message = message

    def __call__(self, value):
        if not _is_new_upload(value):
            return
        try:
            size = value.size
        except Exception:
            return
        if size is None or size <= self.max_bytes:
            return
        raise ValidationError(self.message)

    def __eq__(self, other):
        return (
            isinstance(other, UploadSizeValidator)
            and self.max_bytes == other.max_bytes
            and self.message == other.message
        )

    def deconstruct(self):
        return (
            "src.core.uploads.UploadSizeValidator",
            [self.max_bytes, self.message],
            {},
        )


class HeifUploadValidator:
    """HEIC/HEIF мають стати WebP ще на формі, інакше вітрина їх не покаже."""

    def __call__(self, value):
        if not _is_new_upload(value):
            return
        name = getattr(value, "name", "") or ""
        if not name.lower().endswith((".heic", ".heif")):
            return
        from src.core.images import encode_upload

        encode_upload(value, name)

    def __eq__(self, other):
        return isinstance(other, HeifUploadValidator)

    def deconstruct(self):
        return ("src.core.uploads.HeifUploadValidator", [], {})


_IMAGE_SIZE = UploadSizeValidator(IMAGE_MAX_BYTES, IMAGE_TOO_BIG)
_VIDEO_SIZE = UploadSizeValidator(VIDEO_MAX_BYTES, VIDEO_TOO_BIG)
_FAVICON_SIZE = UploadSizeValidator(FAVICON_MAX_BYTES, FAVICON_TOO_BIG)
_HEIF = HeifUploadValidator()


def annotate_upload(name, formfield):
    if formfield is None:
        return None
    kind = _kind(name, formfield)
    if kind is None:
        return formfield
    if kind == "image":
        _ensure(formfield, _IMAGE_SIZE)
        _ensure(formfield, _HEIF)
        formfield.help_text = _with_limit(formfield.help_text, PHOTO_HINT, _SHORT["image"])
    elif kind == "video":
        _ensure(formfield, _VIDEO_SIZE)
        formfield.help_text = _with_limit(formfield.help_text, VIDEO_HINT, _SHORT["video"])
    else:
        _ensure(formfield, _FAVICON_SIZE)
        formfield.help_text = _with_limit(formfield.help_text, FAVICON_HINT, _SHORT["favicon"])
    return formfield


def annotate_form(form):
    fields = getattr(form, "base_fields", None)
    if fields is None:
        nested = getattr(form, "form", None)
        fields = getattr(nested, "base_fields", None)
    if not fields:
        return form
    for name, field in fields.items():
        annotate_upload(name, field)
    return form


def _kind(name, formfield):
    if isinstance(formfield, ImageField):
        return "image"
    if not isinstance(formfield, FileField):
        return None
    label = str(name or "")
    if label == "favicon" or label.endswith("_favicon"):
        return "favicon"
    if label == "video" or label.endswith("_video") or label.endswith("video"):
        return "video"
    return None


def _ensure(formfield, validator):
    if validator not in formfield.validators:
        formfield.validators.append(validator)


def _with_limit(help_text, limit, replaces):
    text = str(help_text or "").strip()
    if "gestia-upload-limit" in text:
        return help_text
    if not text or text in replaces:
        return format_html('<span class="gestia-upload-limit">{}</span>', limit)
    return format_html(
        '{} <span class="gestia-upload-limit">{}</span>',
        help_text,
        limit,
    )


def _is_new_upload(value):
    if not value or value is False:
        return False
    return not getattr(value, "_committed", False)
