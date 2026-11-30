from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0026_admin_uk_labels"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="is_coming_soon",
            field=models.BooleanField(default=False, verbose_name="Скоро у продажу"),
        ),
    ]
