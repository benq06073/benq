from django import forms

from apps.catalog.constants import CITIES
from apps.core.forms import ControlMixin
from apps.shops.models import Shop


class ShopForm(ControlMixin, forms.ModelForm):
    city = forms.ChoiceField(label="شهر", choices=[(city, city) for city in CITIES])

    class Meta:
        model = Shop
        fields = ["name", "city", "description"]
        labels = {
            "name": "نام فروشگاه",
            "description": "معرفی فروشگاه",
        }
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if len(name) < 3:
            raise forms.ValidationError("نام فروشگاه را حداقل با ۳ نویسه وارد کنید.")
        return name
