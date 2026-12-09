from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from django.core.management.base import BaseCommand

from src.commerce import brand_mail


def _sample_order():
    items = SimpleNamespace(
        all=lambda: [SimpleNamespace(name="Колекція «Дитинство»", qty=1)]
    )
    return SimpleNamespace(
        number="GH-1042",
        items=items,
        total=Decimal("2490"),
        currency="uah",
        ttn="20451234567890",
    )


class Command(BaseCommand):
    help = "Зберігає три листи з прикладними даними в HTML і TXT (нічого не надсилає)."

    def add_arguments(self, parser):
        parser.add_argument("out", help="Папка для файлів.")

    def handle(self, *args, **options):
        out = Path(options["out"]).expanduser()
        out.mkdir(parents=True, exist_ok=True)
        texts = brand_mail.load_texts()
        order = _sample_order()
        built = {
            "promo": brand_mail.build_promo(texts, unsub_url=brand_mail.absolute_url("/rozsylka/vidpysatys/sample/")),
            "order": brand_mail.build_order(texts, order),
            "shipped": brand_mail.build_shipped(texts, order),
        }
        for name, (subject, html, text) in built.items():
            (out / f"{name}.html").write_text(html, encoding="utf-8")
            (out / f"{name}.txt").write_text(f"Тема: {subject}\n\n{text}", encoding="utf-8")
            self.stdout.write(f"{name}: {subject}")
