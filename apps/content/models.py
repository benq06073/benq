from django.db import models
from django.utils import timezone

from apps.catalog.validators import validate_listing_image
from apps.content.validators import validate_banner_link


class BannerQuerySet(models.QuerySet):
    def live(self, placement=None):
        """Active banners whose schedule includes now, in display order."""
        now = timezone.now()
        queryset = self.filter(is_active=True).filter(
            models.Q(starts_at__isnull=True) | models.Q(starts_at__lte=now),
            models.Q(ends_at__isnull=True) | models.Q(ends_at__gt=now),
        )
        if placement:
            queryset = queryset.filter(placement=placement)
        return queryset.order_by("sort_order", "-id")


class Banner(models.Model):
    class Placement(models.TextChoices):
        HOME = "home", "صفحه اصلی"

    title = models.CharField("عنوان", max_length=80)
    kicker = models.CharField("عبارت کوچک بالای عنوان", max_length=60, blank=True)
    cta_text = models.CharField("متن دکمه", max_length=40, blank=True)
    link_url = models.CharField(
        "نشانی مقصد",
        max_length=300,
        validators=[validate_banner_link],
        help_text="مسیر داخلی مثل /phones/ یا آدرس https://",
    )
    image = models.ImageField("تصویر", upload_to="banners/%Y/%m/", validators=[validate_listing_image])
    placement = models.CharField("محل نمایش", max_length=16, choices=Placement.choices, default=Placement.HOME)
    sort_order = models.PositiveSmallIntegerField("ترتیب", default=0)
    is_active = models.BooleanField("فعال", default=True)
    starts_at = models.DateTimeField("شروع نمایش", null=True, blank=True)
    ends_at = models.DateTimeField("پایان نمایش", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = BannerQuerySet.as_manager()

    class Meta:
        verbose_name = "بنر"
        verbose_name_plural = "بنرها"
        ordering = ["placement", "sort_order", "-id"]

    def __str__(self):
        return self.title

    @property
    def is_live(self):
        now = timezone.now()
        return (
            self.is_active
            and (self.starts_at is None or self.starts_at <= now)
            and (self.ends_at is None or now < self.ends_at)
        )


class SiteText(models.Model):
    """An override for one of the keys in `apps.content.texts.SITE_TEXTS`."""

    key = models.CharField("کلید", max_length=60, unique=True)
    value = models.TextField("متن", max_length=600)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "متن سایت"
        verbose_name_plural = "متن‌های سایت"
        ordering = ["key"]

    def __str__(self):
        return self.key
