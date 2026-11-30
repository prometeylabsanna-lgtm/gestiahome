from django.core.management.base import BaseCommand
from django.db import transaction

from src.catalog.catalog_total import align_catalog


class Command(BaseCommand):
    help = "Вирівнює колекції й каталог за фінальними текстами. Ідемпотентна, без видалення записів і файлів."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Показати diff і відкотити запис.",
        )

    def handle(self, *args, **options):
        with transaction.atomic():
            align_catalog(self.stdout)
            if options["dry_run"]:
                transaction.set_rollback(True)
                self.stdout.write("dry-run: без запису")
