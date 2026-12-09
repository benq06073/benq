"""Add Digikala accessory listings (charger / case / glass) without touching phones."""
from __future__ import annotations

import io
import os
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import django
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")
django.setup()

from apps.accounts.models import User  # noqa: E402
from apps.catalog.models import Brand, Listing, ListingImage  # noqa: E402
from apps.catalog.slugs import assign_listing_slug, temporary_listing_slug  # noqa: E402
from apps.shops.models import Shop  # noqa: E402

# Category accent colors for generated product cards
KIND_STYLE = {
    "شارژر": ("#0f766e", "#ccfbf1"),
    "قاب": ("#1d4e89", "#dbeafe"),
    "گلس": ("#7c2d12", "#ffedd5"),
}

PRODUCTS = [
    {
        "dkp": "22564205",
        "brand": "samsung",
        "kind": "شارژر",
        "model_name": "شارژر دیواری ۴۵ وات EP-TA845 به همراه کابل USB-C",
        "model_name_en": "Wall Charger 45W EP-TA845 with USB-C Cable",
        "color": "مشکی",
        "color_hex": "#1c1c1e",
        "price": "3000000",
        "compatible": "Galaxy A56 / A36 / A17 و سایر گوشی‌های USB-C سازگار",
        "description": (
            "شارژر دیواری ۴۵ وات با کابل USB-C به USB-C یک متری. "
            "مناسب گلکسی A56، A36 و گوشی‌های سازگار با شارژ سریع PD. "
            "منبع: دیجی‌کالا dkp-22564205."
        ),
    },
    {
        "dkp": "7122435",
        "brand": "xiaomi",
        "kind": "شارژر",
        "model_name": "شارژر دیواری ۳۳ وات شیائومی MDY-11-EZ به همراه کابل USB-C",
        "model_name_en": "Xiaomi MDY-11-EZ 33W Charger with USB-C Cable",
        "color": "سفید",
        "color_hex": "#f5f5f7",
        "price": "948000",
        "compatible": "Redmi Note 14/15 ، Poco C85 و گوشی‌های شیائومی سازگار",
        "description": (
            "شارژر سوپر فست ۳۳ وات شیائومی مدل MDY-11-EZ همراه کابل USB-C. "
            "منبع: دیجی‌کالا dkp-7122435."
        ),
    },
    {
        "dkp": "23197203",
        "brand": "apple",
        "kind": "شارژر",
        "model_name": "شارژر دیواری ۲۰ وات USB-C مدل MHJ3B/A",
        "model_name_en": "20W USB-C Wall Charger MHJ3B/A",
        "color": "سفید",
        "color_hex": "#f5f5f7",
        "price": "4122500",
        "compatible": "iPhone 17 و سری‌های سازگار اپل",
        "description": (
            "آداپتور ۲۰ وات تک‌پورت USB-C مناسب آیفون ۱۷ و دستگاه‌های PD. "
            "منبع: دیجی‌کالا dkp-23197203."
        ),
    },
    {
        "dkp": "22371165",
        "brand": "samsung",
        "kind": "قاب",
        "model_name": "کاور سامورایی Stone مناسب Galaxy A56 / A36",
        "model_name_en": "Samurai Stone Cover for Galaxy A56 / A36",
        "color": "قرمز",
        "color_hex": "#b91c1c",
        "price": "1161000",
        "compatible": "Samsung Galaxy A56 ، Galaxy A36",
        "description": (
            "قاب دو لایه TPU/PC با محافظ لنز کشویی، استند و حلقه نگهدارنده. "
            "منبع: دیجی‌کالا dkp-22371165."
        ),
    },
    {
        "dkp": "23116152",
        "brand": "apple",
        "kind": "قاب",
        "model_name": "کاور قاب‌گارد لطفی SILMG مناسب iPhone 17",
        "model_name_en": "Ghab Guard Lotfi SILMG Cover for iPhone 17",
        "color": "صورتی تیره",
        "color_hex": "#9d174d",
        "price": "1786000",
        "compatible": "Apple iPhone 17",
        "description": (
            "کاور سیلیکونی مات با حلقه مغناطیسی و محافظ لنز. "
            "منبع: دیجی‌کالا dkp-23116152."
        ),
    },
    {
        "dkp": "22390740",
        "brand": "xiaomi",
        "kind": "قاب",
        "model_name": "کاور یوریل Clear طرح فضانورد مناسب Redmi Note 15 4G",
        "model_name_en": "Yuril Clear Astronaut Cover for Redmi Note 15 4G",
        "color": "شفاف",
        "color_hex": "#e2e8f0",
        "price": "509000",
        "compatible": "Xiaomi Redmi Note 15 4G",
        "description": (
            "کاور شفاف یوریل با طرح فضانورد، پوشش کامل لبه‌ها. "
            "منبع: دیجی‌کالا dkp-22390740."
        ),
    },
    {
        "dkp": "22803192",
        "brand": "apple",
        "kind": "قاب",
        "model_name": "کاور سرای قاب bFlex مناسب iPhone 17",
        "model_name_en": "Saray Ghab bFlex Cover for iPhone 17",
        "color": "سفید",
        "color_hex": "#f5f5f7",
        "price": "569000",
        "compatible": "Apple iPhone 17",
        "description": (
            "کاور مات سبک مناسب آیفون ۱۷ با پوشش کامل. "
            "منبع: دیجی‌کالا dkp-22803192."
        ),
    },
    {
        "dkp": "20707250",
        "brand": "apple",
        "kind": "گلس",
        "model_name": "گلس اپیکوی Ultra Strong مناسب iPhone 17",
        "model_name_en": "Epicoy Ultra Strong Glass for iPhone 17",
        "color": "مشکی",
        "color_hex": "#1c1c1e",
        "price": "1085000",
        "compatible": "Apple iPhone 17 / 17 Pro / 16 Pro",
        "description": (
            "محافظ صفحه فول شیشه‌ای ۹H با نصب آسان و ضدخط. "
            "منبع: دیجی‌کالا dkp-20707250."
        ),
    },
    {
        "dkp": "18895360",
        "brand": "xiaomi",
        "kind": "گلس",
        "model_name": "گلس سامورایی ovglass مناسب Redmi Note 14 4G",
        "model_name_en": "Samurai ovglass for Redmi Note 14 4G",
        "color": "مشکی",
        "color_hex": "#1c1c1e",
        "price": "486900",
        "compatible": "Xiaomi Redmi Note 14 4G",
        "description": (
            "گلس فول ۹H با طراحی ۵D و فناوری ESD، همراه کیت تمیزکننده. "
            "منبع: دیجی‌کالا dkp-18895360."
        ),
    },
    {
        "dkp": "18145865",
        "brand": "xiaomi",
        "kind": "گلس",
        "model_name": "گلس یوریل Super 9D مناسب Redmi Note 14 4G",
        "model_name_en": "Yuril Super 9D Glass for Redmi Note 14 4G",
        "color": "مشکی",
        "color_hex": "#1c1c1e",
        "price": "265000",
        "compatible": "Xiaomi Redmi Note 14 4G",
        "description": (
            "گلس فول‌چسب یوریل با پوشش کامل نمایشگر و مقاومت در برابر ضربه. "
            "منبع: دیجی‌کالا dkp-18145865."
        ),
    },
]


def _font(size: int) -> ImageFont.ImageFont:
    for name in (
        "C:\\Windows\\Fonts\\arial.ttf",
        "C:\\Windows\\Fonts\\tahoma.ttf",
        "C:\\Windows\\Fonts\\seguiemj.ttf",
    ):
        path = Path(name)
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def make_card(item: dict) -> bytes:
    width = height = 900
    accent, soft = KIND_STYLE[item["kind"]]
    img = Image.new("RGB", (width, height), "#f8fafc")
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((48, 48, width - 48, height - 48), radius=36, fill="#ffffff", outline="#e2e8f0", width=3)
    draw.rounded_rectangle((72, 72, width - 72, 168), radius=22, fill=soft)
    title_font = _font(42)
    body_font = _font(30)
    small_font = _font(24)
    draw.text((96, 100), item["kind"], fill=accent, font=title_font)
    # Product silhouette by kind
    cx, cy = width // 2, height // 2 + 20
    if item["kind"] == "شارژر":
        draw.rounded_rectangle((cx - 70, cy - 90, cx + 70, cy + 70), radius=18, fill=accent)
        draw.rectangle((cx - 28, cy - 118, cx + 28, cy - 90), fill="#94a3b8")
        draw.ellipse((cx - 18, cy - 40, cx + 18, cy - 4), fill="#ffffff")
    elif item["kind"] == "قاب":
        draw.rounded_rectangle((cx - 95, cy - 150, cx + 95, cy + 150), radius=40, outline=accent, width=14)
        draw.rounded_rectangle((cx - 70, cy - 125, cx + 70, cy + 125), radius=28, fill=soft)
    else:
        draw.rounded_rectangle((cx - 100, cy - 155, cx + 100, cy + 155), radius=36, fill="#0f172a")
        draw.rounded_rectangle((cx - 78, cy - 130, cx + 78, cy + 100), radius=18, fill="#38bdf8")
        draw.ellipse((cx - 12, cy - 155, cx + 12, cy - 131), fill="#64748b")

    # Wrapped title
    words = item["model_name"].split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if len(trial) > 28 and current:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    y = height - 210
    for line in lines[:3]:
        draw.text((80, y), line, fill="#0f172a", font=body_font)
        y += 38
    draw.text((80, height - 100), f"سازگار: {item['compatible'][:42]}", fill="#64748b", font=small_font)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def main() -> None:
    brands = {brand.slug: brand for brand in Brand.objects.all()}
    seller = User.objects.get(phone="09123000001")
    shop = Shop.objects.filter(owner=seller, status=Shop.Status.APPROVED).first()
    now = timezone.now()
    created = 0
    skipped = 0

    with transaction.atomic():
        for index, item in enumerate(PRODUCTS):
            if Listing.objects.filter(description__contains=f"dkp-{item['dkp']}").exists():
                print(f"skip existing dkp={item['dkp']}")
                skipped += 1
                continue
            brand = brands[item["brand"]]
            listing = Listing.objects.create(
                seller=seller,
                shop=shop,
                brand=brand,
                category=Listing.Category.ACCESSORY,
                model_name=item["model_name"],
                model_name_en=item.get("model_name_en", ""),
                slug=temporary_listing_slug(),
                storage_gb=0,
                ram_gb=0,
                color=item["color"],
                color_hex=item["color_hex"],
                condition=Listing.Condition.LIKE_NEW,
                battery_health=None,
                repair_status=Listing.RepairStatus.ORIGINAL,
                registry_status=Listing.RegistryStatus.UNKNOWN,
                accessories=item["kind"],
                price=Decimal(item["price"]),
                city="تهران",
                description=item["description"],
                seller_kind=Listing.SellerKind.SHOP if shop else Listing.SellerKind.PERSONAL,
                status=Listing.Status.PUBLISHED,
                is_featured=False,
                published_at=now - timedelta(minutes=index + 1),
            )
            assign_listing_slug(listing)
            listing.save(update_fields=["slug"])
            payload = make_card(item)
            image = ListingImage(listing=listing, sort_order=1)
            image.image.save(f"{listing.slug}-1.jpg", ContentFile(payload), save=True)
            created += 1
            print(f"created {listing.slug} price={listing.price} kind={item['kind']}")

    print(f"done created={created} skipped={skipped} total={Listing.objects.count()}")


if __name__ == "__main__":
    main()
