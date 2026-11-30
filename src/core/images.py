"""JPEG/PNG/HEIC → WebP під час збереження нового файлу."""

from __future__ import annotations

import logging
from io import BytesIO
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db.models import ImageField
from django.db.models.signals import pre_save
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

logger = logging.getLogger(__name__)

QUALITY = 82
MAX_SIDE = 2560
MAX_PIXELS = 60_000_000
_CONVERT_SUFFIXES = {".jpg", ".jpeg", ".png", ".heic", ".heif"}
_HEIF_SUFFIXES = {".heic", ".heif"}
_CONVERT_FORMATS = {"JPEG", "PNG", "HEIF", "HEIC"}
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
register_heif_opener()


def encode_upload(uploaded, source_name: str) -> ContentFile | None:
    suffix = Path(source_name or "").suffix.lower()
    if suffix not in _CONVERT_SUFFIXES:
        return None
    cached = getattr(uploaded, "_gestia_webp", None)
    if cached is not None:
        return cached
    _rewind(uploaded)
    image = None
    try:
        image = Image.open(uploaded)
        if image.width * image.height > MAX_PIXELS:
            raise OverflowError("too many pixels")
        image.load()
        if (image.format or "").upper() not in _CONVERT_FORMATS:
            if suffix in _HEIF_SUFFIXES:
                raise ValidationError("Файл iPhone не вдалося перетворити на WebP.")
            return None
        try:
            image = ImageOps.exif_transpose(image) or image
        except Exception:
            pass
        image = _with_alpha(image)
        if max(image.width, image.height) > MAX_SIDE:
            image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
        buffer = BytesIO()
        image.save(buffer, format="WEBP", quality=QUALITY, method=6)
        stem = Path(source_name).stem or "image"
        content = ContentFile(buffer.getvalue(), name=f"{stem}.webp")
        try:
            uploaded._gestia_webp = content
        except Exception:
            pass
        return content
    except ValidationError:
        raise
    except Exception:
        logger.warning("Не вдалося обробити зображення %s", Path(source_name).name)
        if suffix in _HEIF_SUFFIXES:
            raise ValidationError("Файл iPhone не вдалося перетворити на WebP.") from None
        return None
    finally:
        if image is not None:
            image.close()
        _rewind(uploaded)


def convert_fieldfile(fieldfile) -> None:
    if not fieldfile or getattr(fieldfile, "_committed", True):
        return
    source_name = getattr(fieldfile, "name", "") or ""
    content = encode_upload(fieldfile.file, source_name)
    if content is None:
        return
    fieldfile.save(Path(content.name).name, content, save=False)


def convert_images_on_save(sender, instance, raw=False, **kwargs):
    if raw:
        return
    meta = getattr(instance, "_meta", None)
    if meta is None:
        return
    for field in meta.concrete_fields:
        if isinstance(field, ImageField):
            convert_fieldfile(getattr(instance, field.name, None))


def connect() -> None:
    pre_save.connect(convert_images_on_save, dispatch_uid="gestia.images.webp")


def _with_alpha(image: Image.Image) -> Image.Image:
    if image.mode in {"RGBA", "LA"}:
        return image.convert("RGBA")
    if image.mode == "P" and "transparency" in image.info:
        return image.convert("RGBA")
    if image.mode != "RGB":
        return image.convert("RGB")
    return image


def _rewind(uploaded) -> None:
    if hasattr(uploaded, "seek"):
        try:
            uploaded.seek(0)
        except Exception:
            return
