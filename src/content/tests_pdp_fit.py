"""Права колонка бокса у висоту екрана і закриття вікна «Країна та мова».

Поведінка в браузері перевіряється Playwright-скриптом при деплої, тут лише
контракт між шаблоном, CSS і JS, щоб він не розʼїхався.
"""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

STATIC = Path(settings.BASE_DIR) / "src" / "core" / "static"


def _read(*parts: str) -> str:
    return (STATIC.joinpath(*parts)).read_text(encoding="utf-8")


class CollectionFitContractTests(SimpleTestCase):
    def setUp(self):
        self.css = _read("css", "nd", "collection.css")
        self.js = _read("js", "nd", "collection.js")

    def test_side_is_sticky_only_after_js_fitted_it(self):
        # Без підбору масштабу sticky на високій колонці ховає низ колонки.
        blocks = re.findall(r"([^{}]+)\{([^{}]*position:\s*sticky[^{}]*)\}", self.css)
        side_blocks = [sel for sel, _ in blocks if "nd-colp__side" in sel]
        self.assertTrue(side_blocks)
        for selector in side_blocks:
            self.assertIn('data-colp-fit="on"', selector)
        self.assertRegex(
            self.css,
            r'\.nd-colp__main\[data-colp-fit="on"\]\s*>\s*\.nd-colp__side\s*\{[^}]*position:\s*sticky[^}]*height:\s*var\(--colp-avail\)',
        )

    def test_sizes_scale_with_fit_variable_and_keep_floors(self):
        self.assertGreaterEqual(self.css.count("var(--colp-fit, 1)"), 10)
        for floor in ("max(28px, calc(var(--nd-colp-fs-title)", "max(13px, calc(var(--nd-colp-fs-story)"):
            self.assertIn(floor, self.css)

    def test_js_fits_on_desktop_only_with_fallback(self):
        self.assertIn("(min-width: 1024px)", self.js)
        self.assertIn('"--colp-fit"', self.js)
        self.assertIn('"--colp-avail"', self.js)
        self.assertIn('"off"', self.js)
        self.assertIn("resize", self.js)


class RegionDialogContractTests(TestCase):
    def test_close_button_is_not_hidden_in_markup(self):
        html = self.client.get(reverse("home")).content.decode()
        match = re.search(r"<button[^>]*data-region-close[^>]*>", html)
        self.assertIsNotNone(match)
        self.assertNotRegex(match.group(0), r"\bhidden\b")

    def test_js_closes_on_cross_escape_and_backdrop_without_choice(self):
        js = _read("js", "nd", "header.js")
        self.assertIn("function dismissRegion", js)
        self.assertIn('closeBtn.addEventListener("click", dismissRegion)', js)
        self.assertEqual(js.count("dismissRegion();"), 2)  # Esc і клік поза вікном
        self.assertNotIn("closeBtn.hidden", js)
        self.assertIn("gestia.region.dismissed", js)


class StaticVersionTagTests(TestCase):
    def test_collection_and_header_assets_are_versioned(self):
        home = self.client.get(reverse("home")).content.decode()
        self.assertRegex(home, r'/static/js/nd/header\.js\?v=[0-9a-f]{12}"')
        page = self.client.get("/kolektsiia/kvitka-dusha/").content.decode()
        self.assertRegex(page, r'/static/css/nd/collection\.css\?v=[0-9a-f]{12}"')
        self.assertRegex(page, r'/static/js/nd/collection\.js\?v=[0-9a-f]{12}"')
