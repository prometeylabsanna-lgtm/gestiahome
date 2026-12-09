import csv

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email

from src.commerce import brand_mail
from src.commerce.models import EmailSubscriber


class Command(BaseCommand):
    help = (
        "Додає адреси з CSV (колонка email) у підписники. Листів не надсилає. "
        "Без --apply лише показує, скільки адрес буде додано."
    )

    def add_arguments(self, parser):
        parser.add_argument("path", help="CSV-файл із колонкою email.")
        parser.add_argument("--source", default="import", help="Позначка джерела.")
        parser.add_argument("--apply", action="store_true", help="Справді додати адреси.")

    def handle(self, *args, **options):
        try:
            handle = open(options["path"], newline="", encoding="utf-8-sig")
        except OSError as exc:
            raise CommandError(f"Файл не відкрито ({type(exc).__name__})") from exc
        added = existing = invalid = 0
        seen = set()
        with handle:
            reader = csv.DictReader(handle)
            names = {str(name).strip().lower(): name for name in (reader.fieldnames or [])}
            if "email" not in names:
                raise CommandError("У CSV потрібна колонка email.")
            for row in reader:
                email = str(row.get(names["email"]) or "").strip().lower()
                try:
                    validate_email(email)
                except ValidationError:
                    invalid += 1
                    continue
                if email in seen or EmailSubscriber.objects.filter(email__iexact=email).exists():
                    existing += 1
                    continue
                seen.add(email)
                if options["apply"]:
                    brand_mail.register_subscriber(email, options["source"])
                added += 1
        mode = "Додано" if options["apply"] else "Буде додано"
        self.stdout.write(f"{mode}: {added}. Уже є: {existing}. Некоректних: {invalid}.")
        if not options["apply"]:
            self.stdout.write("Нічого не змінено. Додайте --apply.")
