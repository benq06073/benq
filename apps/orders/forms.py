from django import forms
from django.core.validators import RegexValidator

from apps.catalog.constants import CITIES
from apps.core.forms import ControlMixin

PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

mobile_validator = RegexValidator(r"^09\d{9}$", "شماره موبایل معتبر نیست. نمونه: ۰۹۱۲۱۲۳۴۵۶۷")


class ShippingForm(ControlMixin, forms.Form):
    recipient_name = forms.CharField(label="نام و نام خانوادگی گیرنده", max_length=80)
    # Validated in clean_phone, after Persian digits are normalized.
    phone = forms.CharField(label="شماره تماس", max_length=16)
    city = forms.ChoiceField(label="شهر", choices=[(city, city) for city in CITIES])
    address = forms.CharField(
        label="نشانی کامل",
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    def clean_recipient_name(self):
        name = self.cleaned_data["recipient_name"].strip()
        if len(name) < 3:
            raise forms.ValidationError("نام گیرنده را کامل وارد کنید.")
        return name

    def clean_phone(self):
        phone = self.cleaned_data["phone"].translate(PERSIAN_DIGITS).strip()
        phone = phone.replace(" ", "").replace("-", "")
        mobile_validator(phone)
        return phone

    def clean_address(self):
        address = self.cleaned_data["address"].strip()
        if len(address) < 10:
            raise forms.ValidationError("نشانی را کامل‌تر بنویسید.")
        return address


RATING_CHOICES = [
    (5, "۵ - عالی"),
    (4, "۴ - خوب"),
    (3, "۳ - متوسط"),
    (2, "۲ - ضعیف"),
    (1, "۱ - بد"),
]


class ReviewForm(ControlMixin, forms.Form):
    rating = forms.TypedChoiceField(label="امتیاز", choices=RATING_CHOICES, coerce=int)
    comment = forms.CharField(
        label="نظر (اختیاری)",
        required=False,
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def clean_comment(self):
        return self.cleaned_data["comment"].strip()
