from django import forms

from apps.catalog.constants import (
    BRAND_GROUPS,
    CITIES,
    COLOR_HEX,
    PHONE_COLORS,
    PRODUCT_CATEGORIES,
    RAM_CHOICES,
    STORAGE_CHOICES,
)
from apps.catalog.models import Brand, Listing
from apps.core.forms import ControlMixin


class ListingForm(ControlMixin, forms.ModelForm):
    color = forms.ChoiceField(label="رنگ", choices=[(name, name) for name, _hex in PHONE_COLORS])
    storage_gb = forms.TypedChoiceField(
        label="حافظه داخلی",
        choices=[(value, f"{value} گیگابایت") for value in STORAGE_CHOICES],
        coerce=int,
    )
    ram_gb = forms.TypedChoiceField(
        label="رم",
        choices=[(value, f"{value} گیگابایت") for value in RAM_CHOICES],
        coerce=int,
    )
    city = forms.ChoiceField(label="شهر", choices=[(city, city) for city in CITIES])
    price = forms.DecimalField(
        label="قیمت (تومان)",
        min_value=100000,
        max_value=2_000_000_000,
        decimal_places=0,
        max_digits=12,
    )
    battery_health = forms.IntegerField(
        label="سلامت باتری (درصد)",
        required=False,
        min_value=1,
        max_value=100,
        help_text="فقط اگر گوشی این عدد را نشان می‌دهد پر کنید.",
    )

    class Meta:
        model = Listing
        fields = [
            "brand",
            "model_name",
            "storage_gb",
            "ram_gb",
            "color",
            "condition",
            "battery_health",
            "repair_status",
            "registry_status",
            "accessories",
            "price",
            "city",
            "description",
        ]
        labels = {"accessories": "لوازم همراه", "model_name": "مدل گوشی"}
        help_texts = {"accessories": "مثلاً جعبه، کابل، شارژر یا گارد."}
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}

    def clean_model_name(self):
        name = self.cleaned_data["model_name"].strip()
        if len(name) < 2:
            raise forms.ValidationError("نام مدل را کامل‌تر بنویسید.")
        return name

    def clean_description(self):
        text = self.cleaned_data["description"].strip()
        if len(text) < 20:
            raise forms.ValidationError("توضیحات را حداقل در ۲۰ نویسه بنویسید.")
        if len(text) > 4000:
            raise forms.ValidationError("توضیحات نباید بیشتر از ۴۰۰۰ نویسه باشد.")
        return text

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.color_hex = COLOR_HEX[instance.color]
        if commit:
            instance.save()
        return instance


class ListingFilterForm(ControlMixin, forms.Form):
    q = forms.CharField(label="عبارت جست‌وجو", required=False)
    category = forms.ChoiceField(
        label="دسته‌بندی محصول",
        required=False,
        choices=[("", "همه محصولات"), *PRODUCT_CATEGORIES],
    )
    group = forms.ChoiceField(
        label="دسته برند",
        required=False,
        choices=[("", "همه برندها"), *BRAND_GROUPS],
    )
    brand = forms.ChoiceField(label="برند", required=False)
    model = forms.CharField(label="مدل گوشی", required=False, max_length=80)
    storage_gb = forms.TypedChoiceField(
        label="حافظه",
        required=False,
        choices=[("", "همه حافظه‌ها"), *[(str(value), f"{value} گیگابایت") for value in STORAGE_CHOICES]],
        coerce=int,
        empty_value=None,
    )
    ram_gb = forms.TypedChoiceField(
        label="رم",
        required=False,
        choices=[("", "همه رم‌ها"), *[(str(value), f"{value} گیگابایت") for value in RAM_CHOICES]],
        coerce=int,
        empty_value=None,
    )
    condition = forms.ChoiceField(
        label="وضعیت ظاهری",
        required=False,
        choices=[("", "همه وضعیت‌ها"), *Listing.Condition.choices],
    )
    seller_kind = forms.ChoiceField(
        label="نوع فروشنده",
        required=False,
        choices=[("", "همه فروشنده‌ها"), *Listing.SellerKind.choices],
    )
    city = forms.ChoiceField(
        label="شهر",
        required=False,
        choices=[("", "همه شهرها"), *[(city, city) for city in CITIES]],
    )
    min_price = forms.IntegerField(label="حداقل قیمت", required=False, min_value=0)
    max_price = forms.IntegerField(label="حداکثر قیمت", required=False, min_value=0)
    sort = forms.ChoiceField(
        label="مرتب‌سازی",
        required=False,
        choices=[
            ("newest", "جدیدترین"),
            ("price_asc", "ارزان‌ترین"),
            ("price_desc", "گران‌ترین"),
        ],
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        brands = Brand.objects.filter(is_active=True).order_by("sort_order", "name")
        self.fields["brand"].choices = [("", "همه برندها")] + [(brand.slug, brand.name) for brand in brands]

    def clean(self):
        cleaned = super().clean()
        minimum = cleaned.get("min_price")
        maximum = cleaned.get("max_price")
        if minimum is not None and maximum is not None and minimum > maximum:
            self.add_error("max_price", "حداکثر قیمت باید بیشتر از حداقل باشد.")
        return cleaned
