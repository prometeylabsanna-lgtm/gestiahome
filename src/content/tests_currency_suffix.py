import importlib
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase

from src.catalog.models import CatalogCell
from src.catalog.views import _suggest_price
from src.content.models import SiteSettings

_migration = importlib.import_module(
    "src.content.migrations.0068_currency_uah_hryvnia_suffix"
)
uah_suffix_to_hryvnia = _migration.uah_suffix_to_hryvnia
hryvnia_suffix_to_uah = _migration.hryvnia_suffix_to_uah
from src.core.management.commands.load_figma_content import Command
from src.core.templatetags.shop_tags import home_price
from src.core.utils import currency_labels, format_money


class _Apps:
    def get_model(self, app_label, model_name):
        del app_label, model_name
        return SiteSettings


class _Priced:
    is_coming_soon = False
    price_uah = Decimal("4999.00")
    price_eur = Decimal("100.00")


class CurrencySuffixMigrationTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_forward_rewrites_only_exact_uah_and_does_not_create(self):
        site = SiteSettings.load()
        site.currency_uah = "UAH"
        site.save()
        other = SiteSettings.objects.get(pk=1)
        self.assertEqual(other.currency_uah, "UAH")
        uah_suffix_to_hryvnia(_Apps(), None)
        site.refresh_from_db()
        self.assertEqual(site.currency_uah, "грн")

        site.currency_uah = "ABC"
        site.save()
        uah_suffix_to_hryvnia(_Apps(), None)
        site.refresh_from_db()
        self.assertEqual(site.currency_uah, "ABC")

        SiteSettings.objects.all().delete()
        cache.clear()
        uah_suffix_to_hryvnia(_Apps(), None)
        self.assertFalse(SiteSettings.objects.exists())

    def test_reverse_rewrites_only_exact_hryvnia(self):
        site = SiteSettings.load()
        site.currency_uah = "грн"
        site.save()
        hryvnia_suffix_to_uah(_Apps(), None)
        site.refresh_from_db()
        self.assertEqual(site.currency_uah, "UAH")

        site.currency_uah = "гривня"
        site.save()
        hryvnia_suffix_to_uah(_Apps(), None)
        site.refresh_from_db()
        self.assertEqual(site.currency_uah, "гривня")

    def test_model_default_and_price_format(self):
        self.assertEqual(SiteSettings._meta.get_field("currency_uah").default, "грн")
        site = SiteSettings.load()
        site.currency_uah = "грн"
        site.currency_eur = "€"
        site.save()
        cache.clear()
        self.assertEqual(currency_labels()[0], "грн")
        self.assertEqual(home_price({"currency": "uah"}, _Priced()), "4 999 грн")
        self.assertEqual(home_price({"currency": "eur"}, _Priced()), "100 €")
        self.assertEqual(format_money(Decimal("100"), "eur"), "100 €")
        cell = CatalogCell(price_uah=Decimal("850.00"))
        self.assertEqual(cell.price_label, "850 грн")
        self.assertEqual(_suggest_price(_Priced(), "uah"), "4 999 грн")
        self.assertEqual(_suggest_price(_Priced(), "eur"), "100 €")

    def test_seed_rewrites_exact_uah_only(self):
        site = SiteSettings.load()
        site.currency_uah = "UAH"
        site.save()
        cache.clear()
        Command()._settings()
        cache.clear()
        self.assertEqual(SiteSettings.objects.get(pk=1).currency_uah, "грн")

        site = SiteSettings.objects.get(pk=1)
        site.currency_uah = "ABC"
        site.save()
        cache.clear()
        Command()._settings()
        cache.clear()
        self.assertEqual(SiteSettings.objects.get(pk=1).currency_uah, "ABC")
