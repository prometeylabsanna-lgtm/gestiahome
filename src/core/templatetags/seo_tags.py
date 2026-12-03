import hashlib
import os
from functools import lru_cache

from django import template
from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.urls import reverse

from src.core.chrome_css import chrome_payload
from src.core.seo import DESCRIPTION_MAX, TITLE_MAX, clip_text, og_image_bundle, og_image_url
from src.core.seo_ld import build_graph, json_ld_script

register = template.Library()


@register.filter
def clip_title(value):
    return clip_text(value, TITLE_MAX)


@register.filter
def clip_description(value):
    return clip_text(value, DESCRIPTION_MAX)


@register.simple_tag(takes_context=True)
def og_image(context):
    return og_image_url(context)


@register.simple_tag(takes_context=True)
def og_image_meta(context):
    return og_image_bundle(context)


@register.simple_tag
def chrome_css_href():
    _body, token = chrome_payload()
    return reverse("chrome_css") + "?v=" + token


@register.simple_tag(takes_context=True)
def structured_data(context):
    return json_ld_script(build_graph(context))


@lru_cache(maxsize=256)
def _static_token(path: str, mtime_ns: int) -> str:
    found = finders.find(path)
    if not found:
        return ""
    with open(found, "rb") as handle:
        return hashlib.md5(handle.read(), usedforsecurity=False).hexdigest()[:12]


@register.simple_tag
def static_v(path):
    """static + ?v=<хеш вмісту>: nginx кешує /static/ на 30 днів, без версії правки JS/CSS не доходять до відвідувачів."""
    url = static(path)
    found = finders.find(path)
    if not found:
        return url
    try:
        mtime_ns = os.stat(found).st_mtime_ns
    except OSError:
        return url
    token = _static_token(path, mtime_ns)
    return f"{url}?v={token}" if token else url
