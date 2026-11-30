from django.conf import settings
from django.contrib.staticfiles.finders import find
from django.http import (
    FileResponse,
    Http404,
    HttpResponse,
    HttpResponsePermanentRedirect,
    HttpResponseRedirect,
    HttpResponseServerError,
)
from django.shortcuts import render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.i18n import check_for_language

from src.content.theme import build_theme_css
from src.core.i18n import collapse_double_prefix, localize_path, safe_next
from src.core.middleware import language_enabled


def healthz(request):
    return HttpResponse("ok")


def _uploaded_favicon():
    try:
        from src.content.models import SiteSettings

        favicon = getattr(SiteSettings.load(), "favicon", None)
    except Exception:
        return None
    if favicon and getattr(favicon, "name", ""):
        return favicon
    return None


def _favicon_content_type(name: str) -> str:
    lower = (name or "").lower()
    if lower.endswith(".png"):
        return "image/png"
    if lower.endswith(".svg"):
        return "image/svg+xml"
    if lower.endswith(".webp"):
        return "image/webp"
    if lower.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    return "image/x-icon"


def favicon_ico(request):
    uploaded = _uploaded_favicon()
    if uploaded:
        try:
            response = FileResponse(
                uploaded.open("rb"),
                content_type=_favicon_content_type(uploaded.name),
            )
            response["Cache-Control"] = "no-cache, must-revalidate"
            return response
        except (FileNotFoundError, OSError, ValueError):
            pass
    path = find("images/favicon.ico")
    if not path:
        raise Http404
    response = FileResponse(open(path, "rb"), content_type="image/x-icon")
    response["Cache-Control"] = "no-cache, must-revalidate"
    return response


def page_not_found(request, exception):
    request.seo_noindex = True
    try:
        from src.content.models import SiteSettings

        site = SiteSettings.load()
        logo = getattr(site, "logo", None)
        favicon = getattr(site, "favicon", None)
        brand = {
            "logo_url": logo.url if logo else None,
            "favicon_url": favicon.url if favicon else None,
            "logo_alt": getattr(site, "logo_alt", "") or "",
        }
    except Exception:
        brand = {}
    return render(request, "404.html", context={"error_brand": brand}, status=404)


def server_error(request):
    copy = {
        "title": "Щось пішло не так",
        "text": "Спробуйте оновити сторінку або поверніться на головну.",
        "note_en": "Something went wrong. Refresh the page or go back home.",
        "button": "На головну · Home",
    }
    try:
        from src.content.models_errors import ErrorPage

        p = ErrorPage.load()
        if p.title:
            copy["title"] = p.title
        if p.text:
            copy["text"] = p.text
        if p.button:
            copy["button"] = p.button
        if p.note_en:
            copy["note_en"] = p.note_en
    except Exception:
        pass
    try:
        import django.template.loader

        html = django.template.loader.get_template("500.html").render({"error": copy})
        return HttpResponseServerError(html)
    except Exception:
        return HttpResponseServerError("<h1>500</h1>")


def robots_txt(request):
    from src.core.seo import robots_text

    return HttpResponse(robots_text(request), content_type="text/plain")


def llms_txt(request):
    from src.core.seo_llms import llms_text

    return HttpResponse(llms_text(request), content_type="text/plain; charset=utf-8")


def llm_txt(request):
    return HttpResponsePermanentRedirect(reverse("llms"))


def theme_css(request):
    return HttpResponse(build_theme_css(), content_type="text/css")


def chrome_css(request):
    from src.core.chrome_css import chrome_payload

    body, token = chrome_payload()
    response = HttpResponse(body, content_type="text/css; charset=utf-8")
    response["Cache-Control"] = "public, max-age=31536000, immutable"
    response["ETag"] = token
    return response


def _extract_next(request) -> str:
    raw = request.POST.get("next") or request.META.get("HTTP_REFERER") or "/"
    if not url_has_allowed_host_and_scheme(
        raw,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        raw = safe_next(raw)
    else:
        raw = safe_next(raw)
    return raw


@require_POST
def set_language(request):
    lang = request.POST.get("language", "")
    if not check_for_language(lang) or not language_enabled(lang):
        lang = settings.LANGUAGE_CODE
    target = collapse_double_prefix(localize_path(_extract_next(request), lang))
    response = HttpResponseRedirect(target)
    response.set_cookie(settings.LANGUAGE_COOKIE_NAME, lang)
    return response


@require_POST
def set_currency(request):
    currency = request.POST.get("currency", "uah")
    if currency not in {"uah", "eur"}:
        currency = "uah"
    request.session["currency"] = currency
    # Currency only — never touches language cookie / URL prefix.
    target = safe_next(request.POST.get("next") or "/")
    return HttpResponseRedirect(target)
