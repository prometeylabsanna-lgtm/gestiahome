from src.catalog.models import Category


class Subcategory(Category):
    class Meta:
        proxy = True
        verbose_name = "Підкатегорія"
        verbose_name_plural = "Підкатегорії"
