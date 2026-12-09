from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ObjectDoesNotExist
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, phone, password, **extra_fields):
        if not phone:
            raise ValueError("شماره موبایل الزامی است.")
        user = self.model(phone=phone, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, phone, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(phone, password, **extra_fields)

    def create_superuser(self, phone, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", User.Role.BUYER)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("مدیر باید is_staff=True داشته باشد.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("مدیر باید is_superuser=True داشته باشد.")
        return self._create_user(phone, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        BUYER = "buyer", "خریدار"
        PERSONAL = "personal", "فروشنده شخصی"
        SHOP = "shop", "فروشگاه موبایل"

    username = None
    phone = models.CharField("شماره موبایل", max_length=11, unique=True)
    role = models.CharField(
        "نقش",
        max_length=16,
        choices=Role.choices,
        default=Role.BUYER,
    )
    city = models.CharField("شهر", max_length=64, blank=True)

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = []
    objects = UserManager()

    class Meta:
        verbose_name = "کاربر"
        verbose_name_plural = "کاربران"

    def __str__(self):
        return self.phone

    @property
    def display_name(self):
        full_name = self.get_full_name().strip()
        return full_name or self.phone

    def can_post_listing(self):
        return self.is_active and self.role in {self.Role.PERSONAL, self.Role.SHOP}

    def owned_shop(self):
        try:
            return self.shop
        except ObjectDoesNotExist:
            return None
