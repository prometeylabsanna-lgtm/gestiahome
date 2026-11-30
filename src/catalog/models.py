from decimal import Decimal

from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from src.content.media import IMAGE_VALIDATOR, VIDEO_VALIDATOR, MediaChoice
from src.core.models import TimeStampedModel
from src.core.seo import category_meta_description, product_meta_description
from src.core.slug import ensure_new_slug
from src.core.utils import localized


class Category(MediaChoice, TimeStampedModel):
    parent = models.ForeignKey(
        "self",
        verbose_name="Розділ меню",
        null=True,
        blank=True,
        related_name="children",
        on_delete=models.CASCADE,
        limit_choices_to=models.Q(parent__isnull=True) & ~models.Q(slug="kolektsiini-dodatky"),
    )
    slug = models.SlugField("Слаг", max_length=80, unique=True)
    name_uk = models.CharField("Назва", max_length=160)
    name_en = models.CharField("Назва (EN)", max_length=160, blank=True)
    name_fr = models.CharField("Назва (FR)", max_length=160, blank=True)
    image = models.ImageField(
        "Зображення",
        upload_to="categories/",
        blank=True,
        validators=[IMAGE_VALIDATOR],
    )
    video = models.FileField(
        "Відео",
        upload_to="categories/video/",
        blank=True,
        validators=[VIDEO_VALIDATOR],
        help_text="MP4 або WEBM.",
    )
    is_active = models.BooleanField("Активна", default=True)
    sort = models.PositiveIntegerField("Порядок", default=0)
    home_sort = models.PositiveIntegerField("Порядок на головній", null=True, blank=True)
    menu_featured = models.BooleanField("Акцент у меню", default=False)
    filter_sort = models.PositiveSmallIntegerField("Порядок у фільтрі", null=True, blank=True)
    filter_name_uk = models.CharField("Назва у фільтрі", max_length=160, blank=True)
    seo_title_uk = models.CharField(
        "SEO-заголовок",
        max_length=200,
        blank=True,
        help_text="Цільова довжина: 50–60 символів.",
    )
    seo_title_en = models.CharField(
        "SEO-заголовок (EN)",
        max_length=200,
        blank=True,
        help_text="Цільова довжина: 50–60 символів.",
    )
    seo_title_fr = models.CharField(
        "SEO-заголовок (FR)",
        max_length=200,
        blank=True,
        help_text="Цільова довжина: 50–60 символів.",
    )
    seo_description_uk = models.CharField(
        "SEO-опис",
        max_length=300,
        blank=True,
        help_text="Цільова довжина: 140–160 символів.",
    )
    seo_description_en = models.CharField(
        "SEO-опис (EN)",
        max_length=300,
        blank=True,
        help_text="Цільова довжина: 140–160 символів.",
    )
    seo_description_fr = models.CharField(
        "SEO-опис (FR)",
        max_length=300,
        blank=True,
        help_text="Цільова довжина: 140–160 символів.",
    )

    class Meta:
        ordering = ["sort", "name_uk"]
        verbose_name = "Розділ меню"
        verbose_name_plural = "Розділи меню"
        indexes = [models.Index(fields=["is_active", "sort"])]

    def __str__(self):
        name = self.name_uk or self.slug
        parent = getattr(self, "parent", None)
        if parent is not None:
            return f"{parent.name_uk} → {name}"
        return name

    def save(self, *args, **kwargs):
        slug_set = ensure_new_slug(self)
        if slug_set and kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"slug"}
        super().save(*args, **kwargs)

    @property
    def name(self):
        return localized(self, "name")

    def get_absolute_url(self):
        return reverse("category", kwargs={"slug": self.slug})

    @property
    def seo_title(self):
        return localized(self, "seo_title").strip() or f"{self.name} — Gestia"

    @property
    def seo_description(self):
        return category_meta_description(self)

    @property
    def has_public_products(self):
        if self.products.filter(is_active=True).exists():
            return True
        return self.children.filter(is_active=True, products__is_active=True).exists()

    @property
    def filter_label(self):
        return self.name

    def chain(self):
        nodes = []
        node = self
        seen = set()
        while node and node.pk not in seen:
            seen.add(node.pk)
            nodes.append(node)
            node = node.parent
        return list(reversed(nodes))


class ProductAttributeGroup(models.Model):
    class Slug:
        STYLE = "style"
        COLOR = "color"

    slug = models.SlugField("Слаг", max_length=32, unique=True)
    name_uk = models.CharField("Назва", max_length=80)
    name_en = models.CharField("Назва (EN)", max_length=80, blank=True)
    name_fr = models.CharField("Назва (FR)", max_length=80, blank=True)

    class Meta:
        verbose_name = "Група фільтра"
        verbose_name_plural = "Групи фільтрів"

    def __str__(self):
        return self.name_uk

    def save(self, *args, **kwargs):
        slug_set = ensure_new_slug(self)
        if slug_set and kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"slug"}
        super().save(*args, **kwargs)

    @property
    def name(self):
        return localized(self, "name")


class ProductAttribute(models.Model):
    group = models.ForeignKey(
        ProductAttributeGroup,
        verbose_name="Група",
        related_name="values",
        on_delete=models.CASCADE,
    )
    slug = models.SlugField("Слаг", max_length=80)
    name_uk = models.CharField("Назва", max_length=80)
    name_en = models.CharField("Назва (EN)", max_length=80, blank=True)
    name_fr = models.CharField("Назва (FR)", max_length=80, blank=True)
    is_filterable = models.BooleanField("У фільтрі", default=True)
    show_on_pdp = models.BooleanField("На картці", default=True)
    sort = models.PositiveSmallIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["sort", "name_uk"]
        verbose_name = "Значення фільтра"
        verbose_name_plural = "Значення фільтрів"
        constraints = [
            models.UniqueConstraint(fields=["group", "slug"], name="uniq_attr_group_slug")
        ]

    def __str__(self):
        return f"{self.group.name_uk}: {self.name_uk}"

    def save(self, *args, **kwargs):
        extra = {"group_id": self.group_id} if self.group_id else None
        slug_set = ensure_new_slug(self, extra_filter=extra)
        if slug_set and kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"slug"}
        super().save(*args, **kwargs)

    @property
    def name(self):
        return localized(self, "name")


class ProductSet(models.Model):
    slug = models.SlugField("Слаг", max_length=80, unique=True)
    name_uk = models.CharField("Назва", max_length=160)
    name_en = models.CharField("Назва (EN)", max_length=160, blank=True)
    name_fr = models.CharField("Назва (FR)", max_length=160, blank=True)

    class Meta:
        verbose_name = "Сет"
        verbose_name_plural = "Сети"

    def __str__(self):
        return self.name_uk

    def save(self, *args, **kwargs):
        slug_set = ensure_new_slug(self)
        if slug_set and kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"slug"}
        super().save(*args, **kwargs)

    @property
    def name(self):
        return localized(self, "name")


class Product(MediaChoice, TimeStampedModel):
    class Stock(models.TextChoices):
        IN_STOCK = "in_stock", _("В наявності")
        ON_ORDER = "on_order", _("Під замовлення")
        OUT = "out", _("Немає в наявності")

    rich_text_fields = ("description_uk", "description_en", "description_fr")
    category = models.ForeignKey(
        Category,
        verbose_name="Категорія",
        related_name="products",
        on_delete=models.PROTECT,
    )
    product_set = models.ForeignKey(
        ProductSet,
        verbose_name="Сет",
        null=True,
        blank=True,
        related_name="products",
        on_delete=models.SET_NULL,
    )
    sku = models.CharField("Артикул", max_length=64, unique=True)
    slug = models.SlugField("Слаг", max_length=120, unique=True)
    name_uk = models.CharField("Назва", max_length=200)
    name_en = models.CharField("Назва (EN)", max_length=200, blank=True)
    name_fr = models.CharField("Назва (FR)", max_length=200, blank=True)
    description_uk = models.TextField("Опис", blank=True)
    description_en = models.TextField("Опис (EN)", blank=True)
    description_fr = models.TextField("Опис (FR)", blank=True)
    price_uah = models.DecimalField("Ціна, грн", max_digits=10, decimal_places=2)
    price_eur = models.DecimalField("Ціна, євро", max_digits=10, decimal_places=2)
    stock_status = models.CharField(
        "Наявність",
        max_length=16,
        choices=Stock.choices,
        default=Stock.IN_STOCK,
    )
    stock_qty = models.PositiveIntegerField("Залишок, шт", default=0)
    is_active = models.BooleanField("Активний", default=True)
    is_coming_soon = models.BooleanField("Скоро у продажу", default=False)
    is_sale = models.BooleanField("Акція", default=False)
    is_popular = models.BooleanField("Популярний на головній", default=False)
    menu_name_uk = models.CharField("Назва в меню", max_length=200, blank=True)
    menu_name_en = models.CharField("Назва в меню (EN)", max_length=200, blank=True)
    menu_name_fr = models.CharField("Назва в меню (FR)", max_length=200, blank=True)
    price_weight = models.PositiveSmallIntegerField("Насиченість ціни на головній", default=400)
    card_crop = models.CharField(
        "Кадр картки",
        max_length=16,
        choices=[
            ("ukr", "107.6%"),
            ("cover", "cover"),
            ("shysh", "114.41%"),
            ("hnizdo", "114.99%"),
            ("wide", "115.8%"),
        ],
        default="cover",
    )
    name_width = models.PositiveSmallIntegerField("Ширина назви на картці", default=127)
    card_image = models.ImageField(
        "Фото картки",
        upload_to="products/cards/",
        blank=True,
        validators=[IMAGE_VALIDATOR],
    )
    video = models.FileField(
        "Відео картки",
        upload_to="products/cards/video/",
        blank=True,
        validators=[VIDEO_VALIDATOR],
        help_text="MP4 або WEBM.",
    )
    sort = models.PositiveIntegerField("Порядок", default=0)
    filter_attrs = models.ManyToManyField(
        ProductAttribute,
        verbose_name="Фільтри",
        blank=True,
        related_name="products",
    )
    related_manual = models.ManyToManyField(
        "self",
        verbose_name="Схожі",
        blank=True,
        symmetrical=False,
        related_name="related_from",
        help_text="Товари для блоку «Схожі» на сторінці цього товару. Почніть вводити назву.",
    )
    seo_title_uk = models.CharField("SEO-заголовок", max_length=200, blank=True)
    seo_title_en = models.CharField("SEO-заголовок (EN)", max_length=200, blank=True)
    seo_title_fr = models.CharField("SEO-заголовок (FR)", max_length=200, blank=True)
    seo_description_uk = models.CharField("SEO-опис", max_length=300, blank=True)
    seo_description_en = models.CharField("SEO-опис (EN)", max_length=300, blank=True)
    seo_description_fr = models.CharField("SEO-опис (FR)", max_length=300, blank=True)

    class Meta:
        ordering = ["sort", "name_uk"]
        verbose_name = "Товар"
        verbose_name_plural = "Товари"
        indexes = [
            models.Index(fields=["is_active", "category"]),
            models.Index(fields=["sku"]),
        ]

    def __str__(self):
        return self.name_uk

    def save(self, *args, **kwargs):
        slug_set = ensure_new_slug(self)
        status_changed = False
        if self.stock_qty == 0 and self.stock_status == self.Stock.IN_STOCK:
            self.stock_status = self.Stock.OUT
            status_changed = True
        elif self.stock_qty > 0 and self.stock_status == self.Stock.OUT:
            self.stock_status = self.Stock.IN_STOCK
            status_changed = True
        update_fields = kwargs.get("update_fields")
        extra = set()
        if status_changed:
            extra.add("stock_status")
        if slug_set:
            extra.add("slug")
        if extra and update_fields is not None:
            kwargs["update_fields"] = set(update_fields) | extra
        super().save(*args, **kwargs)

    @property
    def name(self):
        return localized(self, "name")

    @property
    def menu_name(self):
        return self.name

    @property
    def description(self):
        return localized(self, "description")

    @property
    def seo_title(self):
        return localized(self, "seo_title") or self.name

    @property
    def seo_description(self):
        return product_meta_description(self)

    def amount(self, currency: str):
        if currency == "eur":
            return self.price_eur
        return self.price_uah

    @property
    def qty_max(self):
        return min(99, self.stock_qty)

    def get_absolute_url(self):
        return reverse("product", kwargs={"slug": self.slug})

    @property
    def storefront_url(self):
        from src.catalog.storefront import storefront_url

        return storefront_url(self)

    def _gallery(self):
        cached = getattr(self, "_prefetched_objects_cache", {})
        if "images" in cached:
            return sorted(cached["images"], key=lambda row: (row.sort, row.pk or 0))
        return list(self.images.order_by("sort", "id"))

    def _image_for(self, flag):
        for image in self._gallery():
            if getattr(image, flag, False):
                return image
        return self.cover

    @property
    def cover(self):
        images = self._gallery()
        return images[0] if images else None

    @property
    def card_photo_url(self):
        if self.is_coming_soon:
            return ""
        cover = self.cover
        if cover is not None:
            if cover.image:
                return cover.image.url
            return cover.poster_src
        if self.card_image:
            return self.card_image.url
        return ""

    @property
    def shows_card_video(self):
        if self.is_coming_soon:
            return False
        cover = self.cover
        return bool(cover and cover.shows_video)

    def _legacy_card(self):
        return self if self.card_image else None

    @property
    def card_media(self):
        """Перше фото товару — каталог, кошик, обране."""
        if self.is_coming_soon:
            return None
        return self.cover or self._legacy_card()

    @property
    def home_media(self):
        if self.is_coming_soon:
            return None
        return self._image_for("show_on_home") or self._legacy_card()

    @property
    def menu_media(self):
        if self.is_coming_soon:
            return None
        return self._image_for("show_in_menu") or self._legacy_card()


class CatalogCell(models.Model):
    class Layout(models.TextChoices):
        SPLIT_START = "split_start", "Сітка і велика"
        ROW = "row", "Ряд"
        SPLIT_END = "split_end", "Велика і сітка"

    class Role(models.TextChoices):
        GRID = "grid", "Картка"
        FEATURE = "feature", "Велика"

    class Crop(models.TextChoices):
        UKR = "ukr", "107.6%"
        COVER = "cover", "cover"
        SHYSH = "shysh", "114.41%"
        HNIZDO = "hnizdo", "114.99%"
        WIDE = "wide", "115.8%"

    class Surface(models.TextChoices):
        MOSAIC = "mosaic", "Мозаїка"
        FILTERS = "filters", "Фільтри"
        MOBILE = "mobile", "Мобільний"
        PDP_MOBILE = "pdp_mobile", "Картки товару"

    class Slot(models.TextChoices):
        FEATURE = "feature", "На всю ширину"
        FEATURE_TALL = "feature_tall", "Висока"
        TILE = "tile", "Плитка"
        TILE_TALL = "tile_tall", "Висока плитка"

    product = models.ForeignKey(
        Product,
        verbose_name="Товар",
        related_name="catalog_cells",
        on_delete=models.CASCADE,
    )
    band = models.PositiveSmallIntegerField("Ряд композиції")
    layout = models.CharField("Композиція", max_length=16, choices=Layout.choices)
    role = models.CharField("Роль", max_length=16, choices=Role.choices)
    sort = models.PositiveSmallIntegerField("Порядок", default=0)
    price_uah = models.DecimalField("Ціна у фреймі, грн", max_digits=10, decimal_places=2)
    crop = models.CharField("Кадр фото", max_length=16, choices=Crop.choices, default=Crop.COVER)
    name_width = models.PositiveSmallIntegerField("Ширина назви", default=127)
    surface = models.CharField(
        "Поверхня",
        max_length=16,
        choices=Surface.choices,
        default=Surface.MOSAIC,
    )
    slot = models.CharField("Слот", max_length=16, choices=Slot.choices, blank=True, default="")
    label_uk = models.CharField("Підпис у фреймі", max_length=200, blank=True)
    label_en = models.CharField("Підпис у фреймі (EN)", max_length=200, blank=True)
    label_fr = models.CharField("Підпис у фреймі (FR)", max_length=200, blank=True)
    is_active = models.BooleanField("Показувати", default=True)
    image = models.ImageField(
        "Фото комірки",
        upload_to="catalog/cells/",
        blank=True,
        validators=[IMAGE_VALIDATOR],
    )

    class Meta:
        ordering = ["band", "sort", "id"]
        verbose_name = "Комірка каталогу"
        verbose_name_plural = "Комірки каталогу"

    def __str__(self):
        return f"{self.surface}:{self.band}:{self.role}:{self.product.name_uk}"

    @property
    def label(self):
        return localized(self, "label") or self.product.name

    @property
    def price_label(self):
        from src.core.utils import currency_labels

        whole = int(Decimal(self.price_uah).quantize(Decimal("1")))
        return f"{whole:,}".replace(",", " ") + " " + currency_labels()[0]

    @property
    def photo_url(self):
        if self.image:
            return self.image.url
        cover = self.product.cover
        if cover is None:
            return ""
        if cover.image:
            return cover.image.url
        return cover.poster_src

    @property
    def media_item(self):
        if self.image:
            return None
        return self.product.cover


class ProductImage(MediaChoice):
    product = models.ForeignKey(
        Product,
        verbose_name="Товар",
        related_name="images",
        on_delete=models.CASCADE,
    )
    image = models.ImageField(
        "Фото",
        upload_to="products/",
        blank=True,
        validators=[IMAGE_VALIDATOR],
        help_text="Перше в списку — картка в каталозі, кошику й обраному.",
    )
    video = models.FileField(
        "Відео",
        upload_to="products/video/",
        blank=True,
        validators=[VIDEO_VALIDATOR],
        help_text="MP4 або WEBM.",
    )
    sort = models.PositiveIntegerField("Порядок", default=0)
    show_on_home = models.BooleanField(
        "На головній",
        default=False,
        help_text="Це фото в блоці популярних на головній.",
    )
    show_in_menu = models.BooleanField(
        "У меню",
        default=False,
        help_text="Це фото в картках меню шапки.",
    )
    frame_height = models.DecimalField("Висота кадру, %", max_digits=6, decimal_places=2, default=Decimal("100"))
    frame_top = models.DecimalField("Зсув кадру, %", max_digits=6, decimal_places=2, default=Decimal("0"))

    class Meta:
        ordering = ["sort", "id"]
        verbose_name = "Фото товару"
        verbose_name_plural = "Фото товару"

    def __str__(self):
        return "Відео" if self.shows_video else "Фото"
