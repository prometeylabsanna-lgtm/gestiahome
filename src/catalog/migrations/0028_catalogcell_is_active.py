from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0027_product_is_coming_soon"),
    ]

    operations = [
        migrations.AddField(
            model_name="catalogcell",
            name="is_active",
            field=models.BooleanField(default=True, verbose_name="Показувати"),
        ),
    ]
