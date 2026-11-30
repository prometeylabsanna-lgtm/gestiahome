"""Копіює готові webp колекцій і привʼязує їх без перекодування."""

from __future__ import annotations

import hashlib
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import F

from src.catalog.models import CatalogCell, Product, ProductImage
from src.content.models import HomeCollection, HomeCollectionImage

STORAGE_DIR = "gestia/2026-11-30"

# slug, sku, номери фото; для бароко далі legacy slugs і legacy skus. Перше фото — головне.
COLLECTIONS = (
    (
        "ukrainske-baroko",
        "COL-BAROKO",
        (1, 2, 3, 4, 5, 6, 7),
        ("ukrainske-borokko",),
        ("COL-BOROKKO",),
    ),
    ("staryi-babusyn-servis", "COL-STARYI-SERVIS", (8, 9, 10, 11, 12)),
    # 14 — велике фото головної (вертикальне під слот 414/600 і 414/779),
    # 13 — мале (горизонтальне, ближче до слота 280/288), далі галерея 23, 24, потім старі 15, 16, наприкінці 28–31.
    ("tartan", "COL-TARTAN", (14, 13, 23, 24, 15, 16, 28, 29, 30, 31)),
    ("aromat-khvoi", "COL-AROMAT-KHVOI", (17, 18, 19, 20, 21, 22)),
    # 27 = dyt-3 (коник) велике фото й картка каталогу,
    # 26 = dyt-2 мале (картка вже обрізана під 280/288),
    # 25 = dyt-1 лише галерея. Порядок галереї 27, 26, 25.
    ("dytynstvo", "COL-DYTYNSTVO", (27, 26, 25)),
)

# sku, slug, файл картки. Товар має вже існувати.
ADDON_PHOTOS = (("ADD-DIDUKH", "didukh-z-pshenytsi", "addon_didukh_card.webp"),)


def _main_filename(number: int) -> str:
    return f"gestia_{number:02d}.webp"


def _card_filename(number: int) -> str:
    return f"gestia_{number:02d}_card.webp"


def _stored(filename: str) -> str:
    return f"{STORAGE_DIR}/{filename}"


def _digest(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def _stored_digest(name: str) -> bytes | None:
    if not default_storage.exists(name):
        return None
    hasher = hashlib.sha256()
    with default_storage.open(name, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.digest()


def _set_name(instance, field: str, stored_name: str, updates: list[str]) -> None:
    if (getattr(instance, field).name or "") == stored_name:
        return
    getattr(instance, field).name = stored_name
    updates.append(field)


def _find(model, field: str, primary: str, legacy: tuple[str, ...]):
    found = model.objects.filter(**{field: primary}).first()
    if found is not None:
        return found
    for key in legacy:
        found = model.objects.filter(**{field: key}).first()
        if found is not None:
            return found
    return None


def _fill_alt(instance, field: str, updates: list[str]) -> None:
    if getattr(instance, field):
        return
    title = instance.title_uk
    if not title:
        return
    setattr(instance, field, title)
    updates.append(field)


class Command(BaseCommand):
    help = "Копіює gestia_NN.webp у media і привʼязує їх до колекції, товару й комірок каталогу."

    def add_arguments(self, parser):
        parser.add_argument("--src", required=True, help="Тека з gestia_NN.webp і gestia_NN_card.webp.")
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Показати зміни й відкотити запис. Файли не копіювати.",
        )

    def handle(self, *args, **options):
        src = Path(options["src"])
        if not src.is_dir():
            raise CommandError(f"Немає теки {src}")
        dry_run = bool(options["dry_run"])
        self.changes = 0
        self._ready: dict[str, str | None] = {}
        with transaction.atomic():
            for row in COLLECTIONS:
                slug, sku, numbers, *legacy = row
                legacy_slugs = legacy[0] if legacy else ()
                legacy_skus = legacy[1] if len(legacy) > 1 else ()
                self._one(src, slug, sku, numbers, legacy_slugs, legacy_skus, dry_run)
            for sku, slug, filename in ADDON_PHOTOS:
                self._addon(src, sku, slug, filename, dry_run)
            if dry_run:
                transaction.set_rollback(True)
        self.stdout.write(f"CHANGES {self.changes}")

    def _one(
        self,
        src: Path,
        slug: str,
        sku: str,
        numbers: tuple[int, ...],
        legacy_slugs: tuple[str, ...],
        legacy_skus: tuple[str, ...],
        dry_run: bool,
    ) -> None:
        large = self._place(src, _main_filename(numbers[0]), dry_run)
        card = self._place(src, _card_filename(numbers[0]), dry_run)
        small = None
        if len(numbers) > 1:
            small = self._place(src, _card_filename(numbers[1]), dry_run)
        gallery: list[tuple[int, str]] = []
        for index, number in enumerate(numbers):
            if index < 2:
                continue
            stored = self._place(src, _main_filename(number), dry_run)
            if stored:
                gallery.append((index, stored))
        self._collection(slug, legacy_slugs, large, small, gallery)
        self._product(sku, legacy_skus, card)

    def _place(self, src: Path, filename: str, dry_run: bool) -> str | None:
        if filename in self._ready:
            return self._ready[filename]
        stored_name = _stored(filename)
        source = src / filename
        if not source.is_file():
            self._warn(f"немає файлу {filename}")
            self._ready[filename] = None
            return None
        data = source.read_bytes()
        if _stored_digest(stored_name) == _digest(data):
            self._ready[filename] = stored_name
            return stored_name
        if not dry_run:
            self._write_exact(stored_name, data)
        self._changed(f"COPIED {stored_name}")
        self._ready[filename] = stored_name
        return stored_name

    def _write_exact(self, stored_name: str, data: bytes) -> None:
        if default_storage.exists(stored_name):
            default_storage.delete(stored_name)
        saved = default_storage.save(stored_name, ContentFile(data))
        if saved != stored_name:
            raise CommandError(f"Сховище повернуло {saved} замість {stored_name}")

    def _collection(
        self,
        slug: str,
        legacy_slugs: tuple[str, ...],
        large: str | None,
        small: str | None,
        gallery: list[tuple[int, str]],
    ) -> None:
        collection = _find(HomeCollection, "slug", slug, legacy_slugs)
        if collection is None:
            self._warn(f"HomeCollection {slug} не знайдено")
            return
        updates: list[str] = []
        if large:
            _set_name(collection, "image_large", large, updates)
            _fill_alt(collection, "alt_large_uk", updates)
        if small:
            _set_name(collection, "image_small", small, updates)
            _fill_alt(collection, "alt_small_uk", updates)
        if updates:
            collection.save(update_fields=updates)
            self._changed(f"UPDATED HomeCollection {slug} {' '.join(updates)}")
        for index, stored in gallery:
            self._gallery(collection, index, stored)

    def _gallery(self, collection: HomeCollection, index: int, stored: str) -> None:
        title = collection.title_uk
        product_id = collection.product_id
        row = HomeCollectionImage.objects.filter(collection=collection, image=stored).first()
        product_ready = product_id is None or (row is not None and row.product_id == product_id)
        if (
            row is not None
            and row.sort == index
            and row.alt_uk == title
            and (row.image.name or "") == stored
            and product_ready
        ):
            return
        defaults = {"sort": index, "alt_uk": title}
        if product_id:
            defaults["product_id"] = product_id
        row, _created = HomeCollectionImage.objects.update_or_create(
            collection=collection,
            image=stored,
            defaults=defaults,
        )
        if (row.image.name or "") != stored:
            row.image.name = stored
            row.save(update_fields=["image"])
        self._changed(f"UPDATED HomeCollectionImage {collection.slug} {stored}")

    def _cover(self, product: Product, name: str) -> None:
        row = (
            ProductImage.objects.filter(product_id=product.pk, image=name)
            .order_by("sort", "id")
            .first()
        )
        if row is None:
            ProductImage.objects.filter(product_id=product.pk).update(sort=F("sort") + 1)
            ProductImage.objects.create(product=product, image=name, sort=0)
            self._changed(f"UPDATED ProductImage {product.sku} cover")
            return
        first = ProductImage.objects.filter(product_id=product.pk).order_by("sort", "id").first()
        if first is not None and first.pk == row.pk:
            return
        ProductImage.objects.filter(product_id=product.pk).exclude(pk=row.pk).update(sort=F("sort") + 1)
        if row.sort != 0:
            row.sort = 0
            row.save(update_fields=["sort"])
        self._changed(f"UPDATED ProductImage {product.sku} cover")

    def _product(self, sku: str, legacy_skus: tuple[str, ...], card: str | None) -> None:
        product = _find(Product, "sku", sku, legacy_skus)
        if product is None:
            self._warn(f"Product {sku} не знайдено")
            return
        if not card:
            return
        updates: list[str] = []
        _set_name(product, "card_image", card, updates)
        if updates:
            product.save(update_fields=updates)
            self._changed(f"UPDATED Product {sku} {' '.join(updates)}")
        self._cover(product, card)
        cells = list(CatalogCell.objects.filter(product_id=product.pk))
        for cell in cells:
            cell_updates: list[str] = []
            _set_name(cell, "image", card, cell_updates)
            if not cell_updates:
                continue
            cell.save(update_fields=cell_updates)
            self._changed(f"UPDATED CatalogCell {cell.pk} image")

    def _addon(self, src: Path, sku: str, slug: str, filename: str, dry_run: bool) -> None:
        stored = self._place(src, filename, dry_run)
        if not stored:
            return
        product = Product.objects.filter(sku=sku).first()
        if product is None:
            product = Product.objects.filter(slug=slug).first()
        if product is None:
            self._warn(f"Product {sku} не знайдено")
            return
        updates: list[str] = []
        _set_name(product, "card_image", stored, updates)
        if updates:
            product.save(update_fields=updates)
            self._changed(f"UPDATED Product {sku} card_image")
        self._cover(product, stored)

    def _warn(self, message: str) -> None:
        self.stderr.write(self.style.WARNING(f"WARNING {message}"))

    def _changed(self, message: str) -> None:
        self.stdout.write(message)
        self.changes += 1
