from django.db import migrations, models
import django.db.models.deletion


def backfill_product(apps, schema_editor):
    del schema_editor
    Image = apps.get_model("content", "HomeCollectionImage")
    for row in Image.objects.select_related("collection").iterator():
        product_id = row.collection.product_id if row.collection_id else None
        if product_id and row.product_id != product_id:
            Image.objects.filter(pk=row.pk).update(product_id=product_id)


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0028_catalogcell_is_active"),
        ("content", "0068_currency_uah_hryvnia_suffix"),
    ]

    operations = [
        migrations.AddField(
            model_name="homecollectionimage",
            name="product",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="collection_photos",
                to="catalog.product",
                verbose_name="Товар",
            ),
        ),
        migrations.RunPython(backfill_product, migrations.RunPython.noop),
    ]
