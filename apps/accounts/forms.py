from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password

from apps.accounts.models import User
from apps.accounts.phone import normalize_phone
from apps.catalog.constants import CITIES
from apps.core.forms import ControlMixin


class PasswordResetRequestForm(ControlMixin, forms.Form):
    phone = forms.CharField(
        label="شماره موبایل",
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "tel"}),
    )

    def clean_phone(self):
        return normalize_phone(self.cleaned_data["phone"])


class PasswordResetVerifyForm(ControlMixin, forms.Form):
    phone = forms.CharField(
        label="شماره موبایل",
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "tel"}),
    )
    code = forms.CharField(
        label="کد پیامک",
        max_length=8,
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "one-time-code"}),
    )

    def clean_phone(self):
        return normalize_phone(self.cleaned_data["phone"])

    def clean_code(self):
        return "".join(ch for ch in self.cleaned_data["code"] if ch.isdigit())


class PasswordResetConfirmForm(ControlMixin, forms.Form):
    password1 = forms.CharField(
        label="رمز جدید",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    password2 = forms.CharField(
        label="تکرار رمز جدید",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_password1(self):
        password = self.cleaned_data["password1"]
        validate_password(password)
        return password

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("password1") and cleaned.get("password2") and cleaned["password1"] != cleaned["password2"]:
            self.add_error("password2", "تکرار رمز عبور یکسان نیست.")
        return cleaned



class PhoneAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label="شماره موبایل",
        widget=forms.TextInput(
            attrs={
                "inputmode": "numeric",
                "autocomplete": "tel",
                "placeholder": "0912xxxxxxx",
                "class": "control",
            }
        ),
    )
    error_messages = {
        "invalid_login": "شماره موبایل یا رمز عبور نادرست است.",
        "inactive": "این حساب غیرفعال است.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password"].label = "رمز عبور"
        self.fields["password"].widget.attrs["class"] = "control"

    def clean_username(self):
        return normalize_phone(self.cleaned_data["username"])


class AuthPhoneForm(ControlMixin, forms.Form):
    phone = forms.CharField(
        label="شماره موبایل",
        widget=forms.TextInput(
            attrs={
                "inputmode": "numeric",
                "autocomplete": "tel",
                "placeholder": "0912xxxxxxx",
            }
        ),
    )

    def clean_phone(self):
        return normalize_phone(self.cleaned_data["phone"])


class AuthPasswordForm(ControlMixin, forms.Form):
    password = forms.CharField(
        label="رمز عبور",
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )


class RegisterForm(ControlMixin, forms.Form):
    first_name = forms.CharField(label="نام", max_length=40)
    last_name = forms.CharField(label="نام خانوادگی", max_length=40, required=False)
    phone = forms.CharField(
        label="شماره موبایل",
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "tel"}),
    )
    city = forms.ChoiceField(label="شهر", choices=[(city, city) for city in CITIES])
    role = forms.ChoiceField(label="نوع حساب", choices=User.Role.choices, widget=forms.RadioSelect)
    shop_name = forms.CharField(label="نام فروشگاه", max_length=120, required=False)
    password1 = forms.CharField(
        label="رمز عبور",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="حداقل ۸ کاراکتر و ترکیبی از حرف و عدد.",
    )
    password2 = forms.CharField(
        label="تکرار رمز عبور",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, *args, locked_phone=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.locked_phone = locked_phone
        if locked_phone:
            self.fields["phone"].initial = locked_phone
            self.fields["phone"].widget.attrs["readonly"] = True
            self.fields["phone"].widget.attrs["autocomplete"] = "off"

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if self.locked_phone and phone != self.locked_phone:
            raise forms.ValidationError("شماره موبایل قابل تغییر نیست.")
        if User.objects.filter(phone=phone).exists():
            raise forms.ValidationError("با این شماره قبلاً ثبت‌نام شده است.")
        return phone

    def clean_password1(self):
        password = self.cleaned_data["password1"]
        validate_password(password)
        return password

    def clean_shop_name(self):
        return self.cleaned_data["shop_name"].strip()

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "تکرار رمز عبور یکسان نیست.")
        if cleaned.get("role") == User.Role.SHOP and len(cleaned.get("shop_name", "")) < 3:
            self.add_error("shop_name", "نام فروشگاه را حداقل با ۳ نویسه وارد کنید.")
        return cleaned

    def save(self):
        data = self.cleaned_data
        return User.objects.create_user(
            phone=data["phone"],
            password=data["password1"],
            first_name=data["first_name"].strip(),
            last_name=data["last_name"].strip(),
            city=data["city"],
            role=data["role"],
        )
