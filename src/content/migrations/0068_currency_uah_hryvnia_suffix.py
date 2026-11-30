from django.db import migrations, models


def uah_suffix_to_hryvnia(apps, schema_editor):
    del schema_editor
    SiteSettings = apps.get_model("content", "SiteSettings")
    SiteSettings.objects.filter(currency_uah="UAH").update(currency_uah="грн")


def hryvnia_suffix_to_uah(apps, schema_editor):
    del schema_editor
    SiteSettings = apps.get_model("content", "SiteSettings")
    SiteSettings.objects.filter(currency_uah="грн").update(currency_uah="UAH")


class Migration(migrations.Migration):

    dependencies = [
        ("content", "0067_site_settings_logo_light"),
    ]

    operations = [
        migrations.AlterField(
            model_name="sitesettings",
            name="currency_uah",
            field=models.CharField(
                default="грн",
                help_text="Після ціни в гривнях, зараз «грн».",
                max_length=8,
                verbose_name="Суфікс гривні",
            ),
        ),
        migrations.RunPython(uah_suffix_to_hryvnia, hryvnia_suffix_to_uah),
    ]
