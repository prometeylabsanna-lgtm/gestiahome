from django.db import migrations


def backfill(apps, schema_editor):
    """Адреси, які вже лишили в заявках «Святкові бокси (email)», стають підписниками.

    Нічого не надсилає: промолист піде лише командою send_promo_email --send.
    """
    del schema_editor
    Inquiry = apps.get_model("commerce", "Inquiry")
    EmailSubscriber = apps.get_model("commerce", "EmailSubscriber")
    seen = {sub.email.lower() for sub in EmailSubscriber.objects.all()}
    for inquiry in Inquiry.objects.filter(kind="waitlist").exclude(email="").order_by("pk"):
        email = inquiry.email.strip().lower()
        if not email or email in seen:
            continue
        seen.add(email)
        EmailSubscriber.objects.create(email=email, source="waitlist")


class Migration(migrations.Migration):

    dependencies = [
        ("commerce", "0011_brand_emails"),
    ]

    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
