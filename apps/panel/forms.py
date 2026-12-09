import re

from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.phone import normalize_phone
from apps.catalog.constants import CITIES, COLOR_HEX, PHONE_COLORS, RAM_CHOICES, STORAGE_CHOICES
from apps.catalog.models import Brand, Listing
from apps.catalog.validators import validate_listing_image
from apps.content.models import Banner
from apps.content.texts import SITE_TEXTS
from apps.core.forms import ControlMixin
from apps.orders.models import Coupon, Order, Payment
from apps.panel import reports

PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
HEX_VALIDATOR = RegexValidator(r"^#[0-9A-Fa-f]{6}$", "رنگ باید به شکل #RRGGBB باشد.")
TRACKING_RE = re.compile(r"^[A-Za-z0-9\-_/ ]{3,64}$")
DATETIME_INPUT = forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")


def _digits(value):
    return str(value or "").translate(PERSIAN_DIGITS).strip()


def _with_current(choices, current):
    """Keep a stored value selectable on edit even if it is not in the standard list."""
    if current in (None, "") or any(str(current) == str(value) for value, _label in choices):
        return choices
    return [*choices, (current, str(current))]


# ---------------------------------------------------------------- filters (GET)


class FilterForm(ControlMixin, forms.Form):
    """Base for list filters: every field optional, invalid input is simply ignored by the view."""

    def clean(self):
        cleaned = super().clean()
        return {key: value for key, value in cleaned.items() if value not in (None, "")}


class ProductFilterForm(FilterForm):
    q = forms.CharField(label="جست‌وجو", required=False, max_length=80)
    status = forms.ChoiceField(label="وضعیت", required=False, choices=[("", "همه وضعیت‌ها"), *Listing.Status.choices])
    brand = forms.ModelChoiceField(label="برند", required=False, queryset=Brand.objects.all(), empty_label="همه برندها")
    seller_kind = forms.ChoiceField(
        label="نوع فروشنده", required=False, choices=[("", "همه"), *Listing.SellerKind.choices]
    )
    featured = forms.ChoiceField(label="ویژه", required=False, choices=[("", "همه"), ("1", "فقط ویژه")])


class OrderFilterForm(FilterForm):
    q = forms.CharField(label="شماره سفارش، موبایل یا نام", required=False, max_length=80)
    status = forms.ChoiceField(label="وضعیت", required=False, choices=[("", "همه وضعیت‌ها"), *Order.Status.choices])
    shipping = forms.ChoiceField(
        label="وضعیت ارسال", required=False, choices=[("", "همه"), *Order.ShippingStatus.choices]
    )


class UserFilterForm(FilterForm):
    q = forms.CharField(label="موبایل، نام یا شهر", required=False, max_length=80)
    role = forms.ChoiceField(label="نقش", required=False, choices=[("", "همه نقش‌ها"), *User.Role.choices])
    state = forms.ChoiceField(
        label="وضعیت حساب",
        required=False,
        choices=[("", "همه"), ("active", "فعال"), ("inactive", "غیرفعال"), ("staff", "مدیران")],
    )


class PaymentFilterForm(FilterForm):
    q = forms.CharField(label="کد تراکنش، پیگیری یا شماره سفارش", required=False, max_length=80)
    status = forms.ChoiceField(label="وضعیت", required=False, choices=[("", "همه وضعیت‌ها"), *Payment.Status.choices])


class ReviewFilterForm(FilterForm):
    q = forms.CharField(label="متن، موبایل یا شماره سفارش", required=False, max_length=80)
    rating = forms.ChoiceField(
        label="امتیاز", required=False, choices=[("", "همه"), *[(str(n), f"{n} ستاره") for n in range(5, 0, -1)]]
    )
    visibility = forms.ChoiceField(
        label="نمایش", required=False, choices=[("", "همه"), ("visible", "نمایش داده می‌شود"), ("hidden", "پنهان")]
    )


class CouponFilterForm(FilterForm):
    q = forms.CharField(label="کد یا عنوان", required=False, max_length=40)
    state = forms.ChoiceField(
        label="وضعیت", required=False, choices=[("", "همه"), ("active", "فعال"), ("inactive", "غیرفعال")]
    )


class AuditFilterForm(FilterForm):
    q = forms.CharField(label="مدیر، عملیات یا توضیح", required=False, max_length=80)


# ---------------------------------------------------------------- products


class ProductForm(ControlMixin, forms.ModelForm):
    seller_phone = forms.CharField(
        label="شماره موبایل فروشنده",
        max_length=16,
        help_text="کاربر باید فروشنده (شخصی یا فروشگاه) و فعال باشد.",
        widget=forms.TextInput(attrs={"inputmode": "numeric", "dir": "ltr"}),
    )
    color = forms.CharField(label="رنگ", max_length=40)
    color_hex = forms.CharField(
        label="کد رنگ", required=False, max_length=7, validators=[HEX_VALIDATOR],
        help_text="اختیاری؛ برای رنگ‌های استاندارد خودکار تعیین می‌شود. نمونه: #1C1C1E",
        widget=forms.TextInput(attrs={"dir": "ltr"}),
    )  # fmt: skip
    storage_gb = forms.TypedChoiceField(label="حافظه داخلی", coerce=int, choices=[])
    ram_gb = forms.TypedChoiceField(label="رم", coerce=int, choices=[])
    city = forms.CharField(label="شهر", max_length=64)
    price = forms.DecimalField(
        label="قیمت (تومان)", min_value=100000, max_value=2_000_000_000, decimal_places=0, max_digits=12
    )
    battery_health = forms.IntegerField(label="سلامت باتری (درصد)", required=False, min_value=1, max_value=100)

    field_order = [
        "seller_phone", "brand", "category", "model_name", "model_name_en", "storage_gb", "ram_gb", "color", "color_hex",
        "condition", "battery_health", "repair_status", "registry_status", "accessories", "price", "city",
        "description", "status", "is_featured",
    ]  # fmt: skip

    class Meta:
        model = Listing
        fields = [
            "brand", "category", "model_name", "model_name_en", "storage_gb", "ram_gb", "color", "condition",
            "battery_health", "repair_status", "registry_status", "accessories", "price", "city",
            "description", "status", "is_featured",
        ]  # fmt: skip
        labels = {
            "model_name": "مدل",
            "category": "دسته‌بندی محصول",
            "accessories": "لوازم همراه",
            "is_featured": "آگهی ویژه",
        }
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        instance = self.instance
        storage = [(value, f"{value} گیگابایت") for value in STORAGE_CHOICES]
        ram = [(value, f"{value} گیگابایت") for value in RAM_CHOICES]
        self.fields["storage_gb"].choices = _with_current(storage, instance.storage_gb if instance.pk else None)
        self.fields["ram_gb"].choices = _with_current(ram, instance.ram_gb if instance.pk else None)
        self.fields["brand"].queryset = Brand.objects.order_by("sort_order", "name")
        self.fields["city"].widget.attrs["list"] = "city-options"
        self.fields["color"].widget.attrs["list"] = "color-options"
        self.fields["is_featured"].widget.attrs["class"] = ""
        if instance.pk:
            self.fields["seller_phone"].initial = instance.seller.phone
        self.city_options = CITIES
        self.color_options = [name for name, _hex in PHONE_COLORS]

    def clean_seller_phone(self):
        phone = normalize_phone(_digits(self.cleaned_data["seller_phone"]))
        seller = User.objects.filter(phone=phone).first()
        if seller is None:
            raise ValidationError("کاربری با این شماره پیدا نشد.")
        if not seller.can_post_listing():
            raise ValidationError("این کاربر فروشنده فعال نیست (نقش باید فروشنده شخصی یا فروشگاه باشد).")
        self.seller = seller
        return phone

    def clean_model_name(self):
        name = self.cleaned_data["model_name"].strip()
        if len(name) < 2:
            raise ValidationError("نام مدل را کامل‌تر بنویسید.")
        return name

    def clean_description(self):
        text = self.cleaned_data["description"].strip()
        if len(text) < 20:
            raise ValidationError("توضیحات را حداقل در ۲۰ نویسه بنویسید.")
        if len(text) > 4000:
            raise ValidationError("توضیحات نباید بیشتر از ۴۰۰۰ نویسه باشد.")
        return text

    def clean(self):
        cleaned = super().clean()
        seller = getattr(self, "seller", None)
        if seller is not None:
            # Set before ModelForm's model validation runs, so Listing.clean() sees the right owner.
            self.instance.seller = seller
            if seller.role == User.Role.SHOP:
                shop = seller.owned_shop()
                if shop is None:
                    self.add_error("seller_phone", "این فروشگاه هنوز صفحه فروشگاه نساخته است.")
                else:
                    self.instance.seller_kind = Listing.SellerKind.SHOP
                    self.instance.shop = shop
            else:
                self.instance.seller_kind = Listing.SellerKind.PERSONAL
                self.instance.shop = None
        if cleaned.get("is_featured") and cleaned.get("status") != Listing.Status.PUBLISHED:
            self.add_error("is_featured", "فقط آگهی منتشرشده می‌تواند ویژه باشد.")
        return cleaned

    def save(self, commit=True):
        listing = super().save(commit=False)
        color_hex = self.cleaned_data.get("color_hex")
        listing.color_hex = color_hex or COLOR_HEX.get(listing.color, "#1c1c1e")
        if listing.status == Listing.Status.PUBLISHED and listing.published_at is None:
            listing.published_at = timezone.now()
        if listing.status != Listing.Status.PUBLISHED:
            listing.is_featured = False
        if commit:
            listing.save()
        return listing


class InventoryRowForm(forms.Form):
    price = forms.DecimalField(min_value=100000, max_value=2_000_000_000, decimal_places=0, max_digits=12)
    status = forms.ChoiceField(
        choices=[
            (Listing.Status.PUBLISHED, "منتشر شده"),
            (Listing.Status.DRAFT, "پنهان (پیش‌نویس)"),
            (Listing.Status.SOLD, "فروخته شده"),
        ]
    )


INVENTORY_ACTIONS = [
    ("publish", "انتشار"),
    ("hide", "پنهان کردن"),
    ("sold", "ثبت فروخته‌شده"),
    ("feature", "ویژه کردن"),
    ("unfeature", "برداشتن ویژه"),
    ("price_percent", "تغییر قیمت (درصد)"),
    ("price_fixed", "تغییر قیمت (مبلغ ثابت، تومان)"),
]


class InventoryBulkForm(forms.Form):
    ids = forms.TypedMultipleChoiceField(coerce=int, choices=[], required=True)
    action = forms.ChoiceField(choices=INVENTORY_ACTIONS)
    amount = forms.IntegerField(required=False, min_value=-1_000_000_000, max_value=1_000_000_000)

    def __init__(self, *args, valid_ids=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["ids"].choices = [(pk, pk) for pk in valid_ids]

    def clean(self):
        cleaned = super().clean()
        action = cleaned.get("action")
        amount = cleaned.get("amount")
        if action in ("price_percent", "price_fixed"):
            if not amount:
                self.add_error("amount", "مقدار تغییر قیمت را وارد کنید.")
            elif action == "price_percent" and not -90 <= amount <= 300:
                self.add_error("amount", "درصد باید بین ۹۰- و ۳۰۰ باشد.")
        return cleaned


# ---------------------------------------------------------------- orders


class ShippingUpdateForm(ControlMixin, forms.Form):
    shipping_status = forms.ChoiceField(label="وضعیت ارسال", choices=Order.ShippingStatus.choices)
    tracking_code = forms.CharField(label="کد رهگیری", required=False, max_length=64, widget=forms.TextInput(attrs={"dir": "ltr"}))
    note = forms.CharField(label="توضیح (اختیاری)", required=False, max_length=255)

    def clean_tracking_code(self):
        code = _digits(self.cleaned_data["tracking_code"])
        if code and not TRACKING_RE.fullmatch(code):
            raise ValidationError("کد رهگیری فقط می‌تواند شامل حرف انگلیسی، عدد و - باشد (۳ تا ۶۴ نویسه).")
        return code

    def clean_note(self):
        return self.cleaned_data["note"].strip()


class OrderNoteForm(ControlMixin, forms.Form):
    admin_note = forms.CharField(
        label="یادداشت داخلی (برای خریدار نمایش داده نمی‌شود)",
        required=False,
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def clean_admin_note(self):
        return self.cleaned_data["admin_note"].strip()


# ---------------------------------------------------------------- users


class UserRoleForm(ControlMixin, forms.Form):
    role = forms.ChoiceField(label="نقش", choices=User.Role.choices)


# ---------------------------------------------------------------- coupons


class CouponForm(ControlMixin, forms.ModelForm):
    class Meta:
        model = Coupon
        fields = [
            "code", "title", "kind", "value", "max_discount", "min_order_total",
            "starts_at", "ends_at", "usage_limit", "per_user_limit", "is_active",
        ]  # fmt: skip
        widgets = {
            "starts_at": DATETIME_INPUT,
            "ends_at": DATETIME_INPUT,
            "code": forms.TextInput(attrs={"dir": "ltr", "autocapitalize": "characters"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("starts_at", "ends_at"):
            self.fields[name].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]
        self.fields["is_active"].widget.attrs["class"] = ""

    def clean_code(self):
        code = _digits(self.cleaned_data["code"]).upper()
        queryset = Coupon.objects.filter(code=code)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise ValidationError("این کد قبلاً ثبت شده است.")
        return code


# ---------------------------------------------------------------- banners and texts


class BannerForm(ControlMixin, forms.ModelForm):
    class Meta:
        model = Banner
        fields = ["title", "kicker", "cta_text", "link_url", "image", "placement", "sort_order", "is_active", "starts_at", "ends_at"]
        widgets = {
            "starts_at": DATETIME_INPUT,
            "ends_at": DATETIME_INPUT,
            "link_url": forms.TextInput(attrs={"dir": "ltr"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("starts_at", "ends_at"):
            self.fields[name].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]
        self.fields["is_active"].widget.attrs["class"] = ""
        self.fields["image"].validators = [validate_listing_image]
        self.fields["image"].help_text = "JPG، PNG یا WEBP تا ۵ مگابایت؛ نسبت تقریبی ۱۶ به ۹ یا عریض‌تر."

    def clean_title(self):
        return self.cleaned_data["title"].strip()

    def clean_link_url(self):
        return self.cleaned_data["link_url"].strip()

    def clean(self):
        cleaned = super().clean()
        starts, ends = cleaned.get("starts_at"), cleaned.get("ends_at")
        if starts and ends and ends <= starts:
            self.add_error("ends_at", "پایان نمایش باید بعد از شروع باشد.")
        return cleaned


def site_text_form_class():
    """Build a form with one field per editable text (blank value restores the built-in default)."""
    fields = {}
    for key, (label, default, max_length, multiline) in SITE_TEXTS.items():
        fields[key] = forms.CharField(
            label=label,
            required=False,
            max_length=max_length,
            help_text=f"پیش‌فرض: {default}" if default else "",
            widget=forms.Textarea(attrs={"rows": 2}) if multiline else forms.TextInput(),
        )

    def clean(self):
        cleaned = forms.Form.clean(self)
        for key in SITE_TEXTS:
            cleaned[key] = (cleaned.get(key) or "").strip()
        return cleaned

    return type("SiteTextForm", (ControlMixin, forms.Form), {**fields, "clean": clean})


# ---------------------------------------------------------------- reports


class ReportForm(ControlMixin, forms.Form):
    kind = forms.ChoiceField(label="نوع گزارش", choices=reports.KINDS)
    year = forms.IntegerField(label="سال (شمسی)", min_value=1390, max_value=1500)
    month = forms.TypedChoiceField(
        label="ماه",
        coerce=int,
        required=False,
        choices=[(i + 1, name) for i, name in enumerate(reports.MONTH_NAMES)],
    )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("kind") == "daily" and not cleaned.get("month"):
            self.add_error("month", "برای گزارش روزانه ماه را انتخاب کنید.")
        return cleaned

