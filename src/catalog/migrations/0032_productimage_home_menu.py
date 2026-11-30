from django.db import migrations, models
from django.db.models import F


def copy_card_image_into_gallery(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    ProductImage = apps.get_model("catalog", "ProductImage")
    for product in Product.objects.exclude(card_image=""):
        name = (product.card_image.name or "").strip()
        if not name:
            continue
        if ProductImage.objects.filter(product_id=product.pk, image=name).exists():
            continue
        ProductImage.objects.filter(product_id=product.pk).update(sort=F("sort") + 1)
        ProductImage.objects.create(product=product, image=name, sort=0)


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0031_category_section_verbose"),
    ]

    operations = [
        migrations.AddField(
            model_name="productimage",
            name="show_on_home",
            field=models.BooleanField(default=False, verbose_name="На головній"),
        ),
        migrations.AddField(
            model_name="productimage",
            name="show_in_menu",
            field=models.BooleanField(default=False, verbose_name="У меню"),
        ),
        migrations.RunPython(copy_card_image_into_gallery, migrations.RunPython.noop),
    ]
