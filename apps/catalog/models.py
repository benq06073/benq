from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from apps.catalog.validators import validate_brand_logo, validate_listing_image
from apps.shops.models import Shop

hex_color = RegexValidator(r"^#[0-9A-Fa-f]{6}$", "رنگ باید به شکل #RRGGBB باشد.")


class ListingQuerySet(models.QuerySet):
    def public(self):
        return (
            self.filter(status=Listing.Status.PUBLISHED, seller__is_active=True)
            .filter(
                Q(seller_kind=Listing.SellerKind.PERSONAL)
                | Q(seller_kind=Listing.SellerKind.SHOP, shop__status=Shop.Status.APPROVED)
            )
            .select_related("brand", "seller", "shop")
            .prefetch_related("images")
        )


class Brand(models.Model):
    name = models.CharField("نام", max_length=64, unique=True)
    slug = models.SlugField(unique=True)
    group = models.CharField("گروه", max_length=16)
    logo = models.FileField(
        "لوگو",
        upload_to="brands/",
        blank=True,
        validators=[validate_brand_logo],
    )
    is_active = models.BooleanField("فعال", default=True)
    sort_order = models.PositiveIntegerField("ترتیب", default=0)

    class Meta:
        verbose_name = "برند"
        verbose_name_plural = "برندها"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class Listing(models.Model):
    class Condition(models.TextChoices):
        LIKE_NEW = "like_new", "در حد نو"
        GOOD = "good", "سالم"
        FAIR = "fair", "آثار استفاده"
        DAMAGED = "damaged", "نیازمند تعمیر"

    class RepairStatus(models.TextChoices):
        ORIGINAL = "original", "بدون تعمیر"
        REPAIRED = "repaired", "تعمیر شده"
        UNKNOWN = "unknown", "نامشخص"

    class RegistryStatus(models.TextChoices):
        REGISTERED = "registered", "رجیستر شده"
        NOT_REGISTERED = "not_registered", "رجیستر نشده"
        UNKNOWN = "unknown", "نامشخص"

    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        PENDING = "pending", "در انتظار بررسی"
        PUBLISHED = "published", "منتشر شده"
        REJECTED = "rejected", "رد شده"
        SOLD = "sold", "فروخته شده"

    class SellerKind(models.TextChoices):
        PERSONAL = "personal", "فروشنده شخصی"
        SHOP = "shop", "فروشگاه"

    class Category(models.TextChoices):
        PHONE = "phone", "گوشی موبایل"
        ACCESSORY = "accessory", "لوازم جانبی"

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="listings",
        verbose_name="فروشنده",
    )
    shop = models.ForeignKey(
        Shop,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="listings",
        verbose_name="فروشگاه",
    )
    brand = models.ForeignKey(Brand, on_delete=models.PROTECT, related_name="listings", verbose_name="برند")
    category = models.CharField(
        "دسته‌بندی",
        max_length=16,
        choices=Category.choices,
        default=Category.PHONE,
        db_index=True,
    )
    model_name = models.CharField("مدل", max_length=180)
    model_name_en = models.CharField("نام انگلیسی", max_length=200, blank=True)
    slug = models.SlugField(max_length=180, unique=True)
    storage_gb = models.PositiveIntegerField("حافظه داخلی")
    ram_gb = models.PositiveIntegerField("رم")
    color = models.CharField("رنگ", max_length=40)
    color_hex = models.CharField(max_length=7, default="#1c1c1e", validators=[hex_color])
    condition = models.CharField("وضعیت ظاهری", max_length=16, choices=Condition.choices)
    battery_health = models.PositiveSmallIntegerField("سلامت باتری", null=True, blank=True)
    repair_status = models.CharField("وضعیت تعمیر", max_length=16, choices=RepairStatus.choices)
    registry_status = models.CharField("رجیستری", max_length=20, choices=RegistryStatus.choices)
    accessories = models.CharField("لوازم همراه", max_length=255, blank=True)
    price = models.DecimalField("قیمت", max_digits=12, decimal_places=0)
    city = models.CharField("شهر", max_length=64)
    description = models.TextField("توضیحات")
    seller_kind = models.CharField("نوع فروشنده", max_length=16, choices=SellerKind.choices)
    status = models.CharField(
        "وضعیت انتشار",
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    is_featured = models.BooleanField("آگهی ویژه", default=False)
    published_at = models.DateTimeField("زمان انتشار", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ListingQuerySet.as_manager()

    class Meta:
        verbose_name = "آگهی"
        verbose_name_plural = "آگهی‌ها"
        ordering = ["-published_at", "-created_at"]
        indexes = [
            models.Index(fields=["status", "-published_at"]),
            models.Index(fields=["city"]),
            models.Index(fields=["price"]),
        ]

    def __str__(self):
        return f"{self.brand} {self.model_name}"

    def clean(self):
        super().clean()
        errors = {}
        if self.price is not None and self.price < 100000:
            errors["price"] = "قیمت را به تومان و حداقل ۱۰۰ هزار تومان وارد کنید."
        if self.battery_health is not None and not 1 <= self.battery_health <= 100:
            errors["battery_health"] = "سلامت باتری باید بین ۱ تا ۱۰۰ باشد."
        if self.seller_kind == self.SellerKind.SHOP and self.shop_id is None:
            errors["shop"] = "آگهی فروشگاه باید به یک فروشگاه وصل باشد."
        if errors:
            raise ValidationError(errors)

    def get_absolute_url(self):
        return reverse("catalog:detail", kwargs={"slug": self.slug})

    @property
    def primary_image(self):
        return self.images.first()


class ListingImage(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField("تصویر", upload_to="listings/%Y/%m/", validators=[validate_listing_image])
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "تصویر آگهی"
        verbose_name_plural = "تصاویر آگهی"
        ordering = ["sort_order", "id"]

    def __str__(self):
        return f"تصویر {self.listing_id}"


class Favorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favorites",
        verbose_name="کاربر",
    )
    listing = models.ForeignKey(
        Listing,
        on_delete=models.CASCADE,
        related_name="favorites",
        verbose_name="آگهی",
    )
    created_at = models.DateTimeField("زمان افزودن", auto_now_add=True)

    class Meta:
        verbose_name = "علاقه‌مندی"
        verbose_name_plural = "علاقه‌مندی‌ها"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "listing"], name="unique_favorite_per_user_listing"),
        ]

    def __str__(self):
        return f"{self.user_id} → {self.listing_id}"


class ListingPriceHistory(models.Model):
    """Independent price snapshot for a single listing. Never shared across products."""

    listing = models.ForeignKey(
        Listing,
        on_delete=models.CASCADE,
        related_name="price_history",
        verbose_name="آگهی",
    )
    price = models.DecimalField("قیمت", max_digits=12, decimal_places=0)
    recorded_at = models.DateTimeField("زمان ثبت", default=timezone.now, db_index=True)

    class Meta:
        verbose_name = "تاریخچه قیمت"
        verbose_name_plural = "تاریخچه قیمت‌ها"
        ordering = ["recorded_at", "id"]
        indexes = [
            models.Index(fields=["listing", "recorded_at"]),
        ]

    def __str__(self):
        return f"{self.listing_id}: {self.price} @ {self.recorded_at}"
