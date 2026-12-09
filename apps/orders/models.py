import secrets
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from apps.catalog.models import Listing

# How long an unpaid order keeps its listings reserved.
PENDING_PAYMENT_TTL = timedelta(minutes=30)
# A gateway payment still pending after this long is probably abandoned and worth a staff look.
STALE_PAYMENT_AFTER = PENDING_PAYMENT_TTL


class CartItem(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cart_items",
        verbose_name="کاربر",
    )
    listing = models.ForeignKey(
        Listing,
        on_delete=models.CASCADE,
        related_name="cart_items",
        verbose_name="آگهی",
    )
    created_at = models.DateTimeField("زمان افزودن", auto_now_add=True)

    class Meta:
        verbose_name = "آیتم سبد خرید"
        verbose_name_plural = "آیتم‌های سبد خرید"
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "listing"], name="unique_cart_user_listing"),
        ]

    def __str__(self):
        return f"{self.user} - {self.listing}"


def new_order_number():
    return "BQ" + timezone.now().strftime("%y%m%d") + secrets.token_hex(3).upper()


# Gateways (ZarinPal) reject very small amounts, so a discount never takes an order below this.
MIN_PAYABLE_TOMAN = 1000

coupon_code_validator = RegexValidator(
    r"^[A-Z0-9_-]{3,32}$",
    "کد باید ۳ تا ۳۲ نویسه و فقط شامل حروف انگلیسی بزرگ، عدد، خط تیره یا زیرخط باشد.",
)


class Coupon(models.Model):
    class Kind(models.TextChoices):
        PERCENT = "percent", "درصدی"
        FIXED = "fixed", "مبلغ ثابت"

    code = models.CharField("کد تخفیف", max_length=32, unique=True, validators=[coupon_code_validator])
    title = models.CharField("عنوان داخلی", max_length=80, blank=True)
    kind = models.CharField("نوع تخفیف", max_length=8, choices=Kind.choices, default=Kind.PERCENT)
    value = models.PositiveIntegerField("مقدار", help_text="درصد (۱ تا ۱۰۰) یا مبلغ به تومان.")
    max_discount = models.PositiveIntegerField(
        "سقف تخفیف (تومان)", null=True, blank=True, help_text="فقط برای تخفیف درصدی؛ خالی یعنی بدون سقف."
    )
    min_order_total = models.PositiveIntegerField("حداقل مبلغ سفارش (تومان)", default=0)
    starts_at = models.DateTimeField("شروع اعتبار", null=True, blank=True)
    ends_at = models.DateTimeField("پایان اعتبار", null=True, blank=True)
    usage_limit = models.PositiveIntegerField("سقف کل استفاده", null=True, blank=True, help_text="خالی یعنی نامحدود.")
    per_user_limit = models.PositiveSmallIntegerField(
        "سقف استفاده هر کاربر", null=True, blank=True, default=1, help_text="خالی یعنی نامحدود."
    )
    is_active = models.BooleanField("فعال", default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_coupons",
        verbose_name="ایجادکننده",
    )
    created_at = models.DateTimeField("زمان ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "کد تخفیف"
        verbose_name_plural = "کدهای تخفیف"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.code

    def clean(self):
        super().clean()
        errors = {}
        if self.code:
            self.code = self.code.strip().upper()
        if self.kind == self.Kind.PERCENT and not (self.value and 1 <= self.value <= 100):
            errors["value"] = "درصد تخفیف باید بین ۱ تا ۱۰۰ باشد."
        if self.kind == self.Kind.FIXED:
            if not self.value or self.value < MIN_PAYABLE_TOMAN:
                errors["value"] = "مبلغ تخفیف باید حداقل ۱٬۰۰۰ تومان باشد."
            if self.max_discount:
                errors["max_discount"] = "سقف تخفیف فقط برای تخفیف درصدی معنی دارد."
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            errors["ends_at"] = "پایان اعتبار باید بعد از شروع باشد."
        if errors:
            raise ValidationError(errors)

    def calculate_discount(self, subtotal):
        """Discount in toman for `subtotal`, never lowering the payable amount below the gateway minimum."""
        subtotal = int(subtotal)
        if self.kind == self.Kind.PERCENT:
            discount = subtotal * self.value // 100
            if self.max_discount:
                discount = min(discount, self.max_discount)
        else:
            discount = self.value
        return max(0, min(discount, subtotal - MIN_PAYABLE_TOMAN))

    def is_within_dates(self, now=None):
        now = now or timezone.now()
        return (self.starts_at is None or self.starts_at <= now) and (self.ends_at is None or now < self.ends_at)


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "در انتظار پرداخت"
        PAID = "paid", "پرداخت شده"
        EXPIRED = "expired", "منقضی شده"
        CONFLICT = "conflict", "نیازمند بررسی"
        CANCELED = "canceled", "لغو شده"
        REFUNDED = "refunded", "بازپرداخت شده"

    class ShippingStatus(models.TextChoices):
        PENDING = "pending", "در انتظار پردازش"
        PROCESSING = "processing", "در حال آماده‌سازی"
        SHIPPED = "shipped", "ارسال شده"
        DELIVERED = "delivered", "تحویل داده شده"
        RETURNED = "returned", "مرجوع شده"

    number = models.CharField("شماره سفارش", max_length=20, unique=True, default=new_order_number, editable=False)
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
        verbose_name="خریدار",
    )
    status = models.CharField("وضعیت", max_length=20, choices=Status.choices, default=Status.PENDING_PAYMENT)
    # `total` is what the buyer pays (after discount); the pre-discount amount is total + discount_amount.
    total = models.DecimalField("مبلغ کل (تومان)", max_digits=12, decimal_places=0)
    discount_amount = models.DecimalField("مبلغ تخفیف (تومان)", max_digits=12, decimal_places=0, default=0)
    coupon = models.ForeignKey(
        Coupon,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
        verbose_name="کد تخفیف",
    )
    coupon_code = models.CharField("کد تخفیف استفاده‌شده", max_length=32, blank=True)
    recipient_name = models.CharField("نام گیرنده", max_length=80)
    phone = models.CharField("شماره تماس", max_length=11)
    city = models.CharField("شهر", max_length=64)
    address = models.TextField("نشانی", max_length=500)
    paid_at = models.DateTimeField("زمان پرداخت", null=True, blank=True)
    shipping_status = models.CharField(
        "وضعیت ارسال", max_length=16, choices=ShippingStatus.choices, default=ShippingStatus.PENDING
    )
    tracking_code = models.CharField("کد رهگیری", max_length=64, blank=True)
    shipped_at = models.DateTimeField("زمان ارسال", null=True, blank=True)
    delivered_at = models.DateTimeField("زمان تحویل", null=True, blank=True)
    admin_note = models.TextField("یادداشت داخلی مدیریت", max_length=1000, blank=True)
    created_at = models.DateTimeField("زمان ثبت", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "سفارش"
        verbose_name_plural = "سفارش‌ها"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["status", "paid_at"]),
        ]

    def __str__(self):
        return self.number

    @property
    def subtotal(self):
        return self.total + self.discount_amount

    def get_absolute_url(self):
        return reverse("orders:detail", kwargs={"number": self.number})

    @property
    def expires_at(self):
        return self.created_at + PENDING_PAYMENT_TTL

    @property
    def is_payable(self):
        return self.status == self.Status.PENDING_PAYMENT and timezone.now() < self.expires_at


class ShippingEvent(models.Model):
    """History of shipping-status changes made from the management panel."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="shipping_events", verbose_name="سفارش")
    status = models.CharField("وضعیت", max_length=16, choices=Order.ShippingStatus.choices)
    tracking_code = models.CharField("کد رهگیری", max_length=64, blank=True)
    note = models.CharField("توضیح", max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="ثبت‌کننده",
    )
    created_at = models.DateTimeField("زمان ثبت", auto_now_add=True)

    class Meta:
        verbose_name = "رویداد ارسال"
        verbose_name_plural = "رویدادهای ارسال"
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.order_id}: {self.status}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items", verbose_name="سفارش")
    # Snapshot fields keep the order readable even if the listing is later edited or deleted.
    listing = models.ForeignKey(
        Listing,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items",
        verbose_name="آگهی",
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sold_items",
        verbose_name="فروشنده",
    )
    title = models.CharField("عنوان", max_length=255)
    price = models.DecimalField("قیمت (تومان)", max_digits=12, decimal_places=0)

    class Meta:
        verbose_name = "قلم سفارش"
        verbose_name_plural = "اقلام سفارش"

    def __str__(self):
        return self.title


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تأیید"
        SUCCEEDED = "succeeded", "موفق"
        FAILED = "failed", "ناموفق"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="payments", verbose_name="سفارش")
    gateway = models.CharField("درگاه", max_length=32)
    # Gateway transaction identifiers only. Card data is never sent to or stored by BENQ.
    authority = models.CharField("کد تراکنش", max_length=64, unique=True)
    ref_id = models.CharField("شماره پیگیری", max_length=64, blank=True)
    amount = models.DecimalField("مبلغ (تومان)", max_digits=12, decimal_places=0)
    status = models.CharField("وضعیت", max_length=16, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField("زمان ایجاد", auto_now_add=True)
    updated_at = models.DateTimeField("آخرین تغییر", auto_now=True)

    class Meta:
        verbose_name = "پرداخت"
        verbose_name_plural = "پرداخت‌ها"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.gateway}:{self.authority}"


class SellerReview(models.Model):
    """A buyer's rating of a seller, allowed once per paid order and seller."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="reviews", verbose_name="سفارش")
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews_received",
        verbose_name="فروشنده",
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews_given",
        verbose_name="خریدار",
    )
    rating = models.PositiveSmallIntegerField(
        "امتیاز",
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comment = models.TextField("نظر", max_length=500, blank=True)
    # Hidden reviews stay in the database but are excluded from public ratings and comment lists.
    is_visible = models.BooleanField("نمایش در سایت", default=True)
    moderated_at = models.DateTimeField("زمان بررسی مدیریت", null=True, blank=True)
    created_at = models.DateTimeField("زمان ثبت", auto_now_add=True)

    class Meta:
        verbose_name = "امتیاز فروشنده"
        verbose_name_plural = "امتیازهای فروشندگان"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["order", "seller"], name="unique_review_per_order_seller"),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5),
                name="review_rating_between_1_and_5",
            ),
        ]

    def __str__(self):
        return f"{self.order_id} → {self.seller_id}: {self.rating}"
