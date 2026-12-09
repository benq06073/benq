"""Replace demo listings with 10 real Digikala phones (local seed only)."""
from __future__ import annotations

import os
import re
import sys
import urllib.request
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import django
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")
django.setup()

from apps.accounts.models import User  # noqa: E402
from apps.catalog.models import Brand, Listing, ListingImage  # noqa: E402
from apps.catalog.slugs import assign_listing_slug, temporary_listing_slug  # noqa: E402
from apps.shops.models import Shop  # noqa: E402

FA_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٬،", "0123456789,,")
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


def parse_price(text: str) -> int:
    cleaned = text.translate(FA_DIGITS).replace(",", "").replace(" ", "")
    return int(cleaned)


PRODUCTS = [
    {
        "dkp": "21660239",
        "brand": "samsung",
        "model_name": "Galaxy A57 5G",
        "storage_gb": 256,
        "ram_gb": 8,
        "color": "مشکی",
        "color_hex": "#1c1c1e",
        "price": "171499000",
        "city": "تهران",
        "seller_phone": "09123000002",
        "featured": True,
        "accessories": "جعبه و کابل",
        "image": "https://dkstatics-public.digikala.com/digikala-products/3784ab9b894f5dfdc10d64cd3704e532d72b0f0e_1790687841.jpg",
        "extra_images": [
            "https://dkstatics-public.digikala.com/digikala-products/39dd8f519401c218942b922b35a16193003ff427_1790689222.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/fcc13c6bfab04b57224a83ae00a4de7ba814940a_1795507456.jpg",
        ],
        "description": (
            "گلکسی A57 سامسونگ با نمایشگر ۶.۷ اینچی Super AMOLED، رم ۸ و حافظه ۲۵۶ گیگابایت. "
            "قیمت و مشخصات بر اساس صفحه دیجی‌کالا (dkp-21660239) در زمان جمع‌آوری."
        ),
    },
    {
        "dkp": "20135132",
        "brand": "samsung",
        "model_name": "Galaxy S25 FE",
        "storage_gb": 256,
        "ram_gb": 8,
        "color": "آبی",
        "color_hex": "#1d4e89",
        "price": "220999000",
        "city": "تهران",
        "seller_phone": "09123000001",
        "featured": True,
        "accessories": "جعبه و کابل",
        "image": "https://dkstatics-public.digikala.com/digikala-products/55582a9ac4add1b88050b458e7d490564b3ac4b6_1759667022.jpg",
        "description": (
            "گلکسی S25 FE سامسونگ با حافظه ۲۵۶ و رم ۸ گیگابایت، نسخه ویتنام. "
            "منبع قیمت: دیجی‌کالا dkp-20135132."
        ),
    },
    {
        "dkp": "18575915",
        "brand": "samsung",
        "model_name": "Galaxy A56",
        "storage_gb": 256,
        "ram_gb": 8,
        "color": "بنفش",
        "color_hex": "#5b3a8c",
        "price": "148004000",
        "city": "اصفهان",
        "seller_phone": "09123000001",
        "featured": False,
        "accessories": "جعبه",
        "image": "https://dkstatics-public.digikala.com/digikala-products/abb89918836e519343bdad17448cda4adeff4d4e_1746028045.jpg",
        "extra_images": [
            "https://dkstatics-public.digikala.com/digikala-products/10a4450bf6882a6cf041d5f64d617d34f908f59c_1752427247.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/1f36893dd52378e597d14e5bd70c2f49abe9ccda_1752427247.jpg",
        ],
        "description": (
            "گلکسی A56 سامسونگ با حافظه ۲۵۶ و رم ۸ گیگابایت، نسخه ویتنام. "
            "منبع قیمت: دیجی‌کالا dkp-18575915."
        ),
    },
    {
        "dkp": "18577783",
        "brand": "samsung",
        "model_name": "Galaxy A36",
        "storage_gb": 256,
        "ram_gb": 8,
        "color": "سبز",
        "color_hex": "#1f7a4d",
        "price": "123900000",
        "city": "کرج",
        "seller_phone": "09121000001",
        "featured": False,
        "accessories": "جعبه و کابل",
        "image": "https://dkstatics-public.digikala.com/digikala-products/6cd26d265db5b92dc3a8c1f24aeefe38f5474c08_1747563608.jpg",
        "extra_images": [
            "https://dkstatics-public.digikala.com/digikala-products/8651eff3abeb0eef2f94b01bb86cccb1f5c578cf_1755595756.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/77d461069e76c6216f9154b8d42ac81e0ce2b405_1755595756.jpg",
        ],
        "description": (
            "گلکسی A36 سامسونگ با حافظه ۲۵۶ و رم ۸ گیگابایت، نسخه ویتنام. "
            "منبع قیمت: دیجی‌کالا dkp-18577783."
        ),
    },
    {
        "dkp": "20490714",
        "brand": "samsung",
        "model_name": "Galaxy A17 4G",
        "storage_gb": 128,
        "ram_gb": 6,
        "color": "مشکی",
        "color_hex": "#1c1c1e",
        "price": "73599000",
        "city": "مشهد",
        "seller_phone": "09121000002",
        "featured": False,
        "accessories": "جعبه و شارژر",
        "image": "https://dkstatics-public.digikala.com/digikala-products/68a4f680e47e209c5b090c5479004a3902342d07_1771839003.jpg",
        "description": (
            "گلکسی A17 4G سامسونگ با حافظه ۱۲۸ و رم ۶ گیگابایت، نسخه ویتنام. "
            "منبع قیمت: دیجی‌کالا dkp-20490714."
        ),
    },
    {
        "dkp": "20110012",
        "brand": "samsung",
        "model_name": "Galaxy A07",
        "storage_gb": 128,
        "ram_gb": 4,
        "color": "مشکی",
        "color_hex": "#1c1c1e",
        "price": "50199000",
        "city": "شیراز",
        "seller_phone": "09121000002",
        "featured": False,
        "accessories": "جعبه",
        "image": "https://dkstatics-public.digikala.com/digikala-products/69c8ee8dcb6d825fdb6de8a8515b2a45b4fb7a79_1763385430.jpg",
        "description": (
            "گلکسی A07 سامسونگ با حافظه ۱۲۸ و رم ۴ گیگابایت. "
            "منبع قیمت: دیجی‌کالا dkp-20110012."
        ),
    },
    {
        "dkp": "20127115",
        "brand": "apple",
        "model_name": "iPhone 17",
        "storage_gb": 256,
        "ram_gb": 8,
        "color": "سفید",
        "color_hex": "#f4f4f5",
        "price": "404999000",
        "city": "تهران",
        "seller_phone": "09123000002",
        "featured": True,
        "accessories": "جعبه و کابل",
        "image": "https://dkstatics-public.digikala.com/digikala-products/0a8fff942ea8ee0359edadad85daae399b0e357c_1763462145.jpg",
        "description": (
            "آیفون ۱۷ نسخه CH با حافظه ۲۵۶ و رم ۸ گیگابایت، نات اکتیو. "
            "منبع قیمت: دیجی‌کالا dkp-20127115."
        ),
    },
    {
        "dkp": "21190850",
        "brand": "xiaomi",
        "model_name": "Redmi Note 15 4G",
        "storage_gb": 256,
        "ram_gb": 8,
        "color": "آبی",
        "color_hex": "#1d4e89",
        "price": "89699000",
        "city": "تبریز",
        "seller_phone": "09121000001",
        "featured": False,
        "accessories": "جعبه و شارژر",
        "image": "https://dkstatics-public.digikala.com/digikala-products/8f4c60af446ea82cd1ef27e1f182c94afaf0a990_1771749697.jpg",
        "description": (
            "ردمی نوت ۱۵ نسخه ۴G با حافظه ۲۵۶ و رم ۸ گیگابایت. "
            "منبع قیمت: دیجی‌کالا dkp-21190850."
        ),
    },
    {
        "dkp": "20433985",
        "brand": "xiaomi",
        "model_name": "Poco C85 4G",
        "storage_gb": 256,
        "ram_gb": 8,
        "color": "مشکی",
        "color_hex": "#1c1c1e",
        "price": "68300000",
        "city": "اهواز",
        "seller_phone": "09121000002",
        "featured": False,
        "accessories": "جعبه و کابل",
        "image": "https://dkstatics-public.digikala.com/digikala-products/e5ceedb39851fcc2e8d180781cc1ea3ae900c349_1767804382.jpg",
        "description": (
            "پوکو C85 نسخه ۴G با حافظه ۲۵۶ و رم ۸ گیگابایت. "
            "منبع قیمت: دیجی‌کالا dkp-20433985."
        ),
    },
    {
        "dkp": "17580036",
        "brand": "xiaomi",
        "model_name": "Redmi Note 14 4G",
        "storage_gb": 256,
        "ram_gb": 8,
        "color": "سبز",
        "color_hex": "#1f7a4d",
        "price": "87199000",
        "city": "تهران",
        "seller_phone": "09123000001",
        "featured": False,
        "accessories": "جعبه و گارد",
        "image": "https://dkstatics-public.digikala.com/digikala-products/c0a7ce006d11c222bce16bd3cdd8d79aeb6689bc_1738134271.jpg",
        "extra_images": [
            "https://dkstatics-public.digikala.com/digikala-products/88157b793d6917465ea6e47f66d3c23a0cd42fd2_1751272745.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/e2af2084a89c11d4d90ddb371cc45d494584f531_1740568724.jpg",
        ],
        "description": (
            "ردمی نوت ۱۴ نسخه ۴G با حافظه ۲۵۶ و رم ۸ گیگابایت. "
            "منبع قیمت: دیجی‌کالا dkp-17580036."
        ),
    },
]


def download(url: str) -> bytes:
    clean = re.sub(r"\?.*$", "", url)
    request = urllib.request.Request(clean, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=40) as response:
        payload = response.read()
    if len(payload) < 5000:
        raise RuntimeError(f"image too small for {clean}")
    return payload


def main() -> None:
    brands = {brand.slug: brand for brand in Brand.objects.all()}
    users = {user.phone: user for user in User.objects.all()}
    shops = {shop.owner_id: shop for shop in Shop.objects.filter(status=Shop.Status.APPROVED)}

    with transaction.atomic():
        deleted = Listing.objects.count()
        Listing.objects.all().delete()
        print(f"deleted listings: {deleted}")

        now = timezone.now()
        for index, item in enumerate(PRODUCTS):
            seller = users[item["seller_phone"]]
            brand = brands[item["brand"]]
            shop = shops.get(seller.id) if seller.role == User.Role.SHOP else None
            listing = Listing.objects.create(
                seller=seller,
                shop=shop,
                brand=brand,
                category=Listing.Category.PHONE,
                model_name=item["model_name"],
                model_name_en=item.get("model_name_en", item["model_name"]),
                slug=temporary_listing_slug(),
                storage_gb=item["storage_gb"],
                ram_gb=item["ram_gb"],
                color=item["color"],
                color_hex=item["color_hex"],
                condition=Listing.Condition.LIKE_NEW,
                battery_health=None,
                repair_status=Listing.RepairStatus.ORIGINAL,
                registry_status=Listing.RegistryStatus.REGISTERED,
                accessories=item["accessories"],
                price=Decimal(item["price"]),
                city=item["city"],
                description=item["description"],
                seller_kind=Listing.SellerKind.SHOP if shop else Listing.SellerKind.PERSONAL,
                status=Listing.Status.PUBLISHED,
                is_featured=item["featured"],
                published_at=now - timedelta(hours=index + 1),
            )
            assign_listing_slug(listing)
            listing.save(update_fields=["slug"])
            urls = [item["image"], *item.get("extra_images", [])]
            order = 1
            for url in urls:
                try:
                    payload = download(url)
                except Exception as exc:  # noqa: BLE001
                    print(f"skip image {url}: {exc}")
                    continue
                image = ListingImage(listing=listing, sort_order=order)
                image.image.save(f"{listing.slug}-{order}.jpg", ContentFile(payload), save=True)
                order += 1
            print(f"created {listing.slug} images={listing.images.count()} price={listing.price}")

    print("done", Listing.objects.count())


if __name__ == "__main__":
    main()
