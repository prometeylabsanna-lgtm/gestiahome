from django.db import migrations


def _blank(value):
    return not str(value or "").strip()


def seed(apps, schema_editor):
    """Заповнює лише порожні поля: ручні правки адміна не чіпаємо."""
    del schema_editor
    from src.content.email_defaults import BRAND_EMAIL_DEFAULTS

    BrandEmails = apps.get_model("content", "BrandEmails")
    obj, created = BrandEmails.objects.get_or_create(pk=1)
    if created:
        return
    changed = []
    for name, value in BRAND_EMAIL_DEFAULTS.items():
        if isinstance(value, bool):
            continue
        if _blank(getattr(obj, name, "")):
            setattr(obj, name, value)
            changed.append(name)
    if changed:
        obj.save(update_fields=changed)


class Migration(migrations.Migration):

    dependencies = [
        ("content", "0070_brand_emails"),
    ]

    operations = [
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
