import time

from django.core.management.base import BaseCommand

from src.commerce import brand_mail
from src.commerce.models import EmailSubscriber


class Command(BaseCommand):
    help = (
        "Промолист −5% підписникам. За замовчуванням лише показує одержувачів; "
        "надсилає тільки з --send. Пропускає вже надіслані й відписаних."
    )

    def add_arguments(self, parser):
        parser.add_argument("--send", action="store_true", help="Справді надіслати листи.")
        parser.add_argument("--limit", type=int, default=0, help="Не більше N листів за запуск.")
        parser.add_argument(
            "--pause",
            type=float,
            default=0.5,
            help="Пауза між листами, секунди (захист від ліміту SMTP).",
        )

    def handle(self, *args, **options):
        queryset = EmailSubscriber.objects.filter(
            promo_sent_at__isnull=True, unsubscribed_at__isnull=True
        ).order_by("pk")
        total = queryset.count()
        limit = max(int(options["limit"] or 0), 0)
        rows = list(queryset[:limit] if limit else queryset)
        skipped = EmailSubscriber.objects.exclude(
            promo_sent_at__isnull=True, unsubscribed_at__isnull=True
        ).count()
        if not options["send"]:
            self.stdout.write(f"Пробний запуск. Одержувачів: {len(rows)} із {total}. Пропущено: {skipped}.")
            for sub in rows:
                self.stdout.write(f"  {sub.email}")
            self.stdout.write("Нічого не надіслано. Щоб надіслати, додайте --send.")
            return
        sent = failed = 0
        for index, sub in enumerate(rows):
            if brand_mail.send_promo(sub.pk):
                sent += 1
            else:
                failed += 1
            if options["pause"] and index < len(rows) - 1:
                time.sleep(options["pause"])
        self.stdout.write(f"Надіслано: {sent}. Не надіслано: {failed}. Пропущено раніше: {skipped}.")
