import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


class Shop(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تأیید"
        APPROVED = "approved", "تأیید شده"
        BLOCKED = "blocked", "مسدود"

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="shop",
        verbose_name="مالک",
    )
    name = models.CharField("نام فروشگاه", max_length=120)
    slug = models.SlugField("نشانی", max_length=140, unique=True, blank=True)
    city = models.CharField("شهر", max_length=64)
    phone = models.CharField("تلفن", max_length=11, blank=True)
    description = models.TextField("توضیحات", blank=True)
    status = models.CharField(
        "وضعیت",
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "فروشگاه"
        verbose_name_plural = "فروشگاه‌ها"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or f"shop-{uuid.uuid4().hex[:8]}"
            slug = base[:140]
            number = 2
            while Shop.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                suffix = f"-{number}"
                slug = f"{base[:140 - len(suffix)]}{suffix}"
                number += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("shops:detail", kwargs={"slug": self.slug})

    def product_count(self):
        return self.listings.filter(status="published", seller__is_active=True).count()
