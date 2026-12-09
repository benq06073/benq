"""Update Digikala listings with full titles, descriptions, and gallery images."""
from __future__ import annotations

import os
import re
import sys
import urllib.request
from pathlib import Path

import django
from django.core.files.base import ContentFile
from django.db import transaction

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")
django.setup()

from apps.catalog.models import Listing, ListingImage  # noqa: E402
from apps.catalog.slugs import assign_listing_slug  # noqa: E402

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def download(url: str) -> bytes:
    clean = re.sub(r"\?.*$", "", url)
    request = urllib.request.Request(clean, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=40) as response:
        payload = response.read()
    if len(payload) < 4000:
        raise RuntimeError(f"small image: {clean}")
    return payload


DATA = {
    "dk-21660239-galaxy-a57-5g": {
        "model_name": "گوشی موبایل سامسونگ مدل Galaxy A57 دو سیم‌کارت ظرفیت 256 گیگابایت و رم 8 گیگابایت - ویتنام",
        "model_name_en": "Samsung Galaxy A57 Dual SIM Storage 256GB And RAM 8GB Mobile Phone - Vietnam",
        "color": "خاکستری",
        "color_hex": "#6b7280",
        "description": (
            "گوشی موبایل سامسونگ Galaxy A57 یک شاهکار مدرن در دسته میان‌رده‌های پرقدرت است که با هدف "
            "پاسخگویی به نیازهای گیمرها و کاربران حرفه‌ای روانه بازار شده است. این دستگاه با ضخامت "
            "خیره‌کننده ۶.۹ میلی‌متر و وزنی معادل ۱۷۹ گرم، یکی از خوش‌دست‌ترین و باریک‌ترین گوشی‌های بازار "
            "به شمار می‌رود. ترکیب شیشه در قاب پشت و جلو همراه با فریم آلومینیومی، در کنار گواهی ضدآب و "
            "گرد و غبار IP68، دوام و زیبایی فوق‌العاده‌ای به آن بخشیده است. در بخش سخت‌افزار، تراشه قدرتمند "
            "۴ نانومتری Exynos 1680 به همراه نمایشگر ۶.۷ اینچی Super AMOLED با نرخ نوسازی ۱۲۰ هرتز، "
            "دوربین اصلی ۵۰ مگاپیکسلی و باتری ۵۰۰۰ میلی‌آمپرساعتی با شارژ ۴۵ وات قرار گرفته است.\n\n"
            "منبع: صفحه محصول دیجی‌کالا dkp-21660239"
        ),
        "images": [
            "https://dkstatics-public.digikala.com/digikala-products/3784ab9b894f5dfdc10d64cd3704e532d72b0f0e_1790687841.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/39dd8f519401c218942b922b35a16193003ff427_1790689222.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/fcc13c6bfab04b57224a83ae00a4de7ba814940a_1795507456.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/7bf3f07f4ced0328e3578c06c890f06b92cca8ab_1795507455.jpg",
        ],
    },
    "dk-20135132-galaxy-s25-fe": {
        "model_name": "گوشی موبایل سامسونگ مدل Galaxy S25 FE دو سیم کارت ظرفیت 256 گیگابایت و رم 8 گیگابایت - ویتنام",
        "model_name_en": "Samsung Galaxy S25 FE Dual SIM Storage 256GB And 8GB Mobile Phone - Vietnam",
        "color": "سرمه‌ای",
        "color_hex": "#1f2a44",
        "description": (
            "سامسونگ با معرفی Galaxy S25 FE بار دیگر نشان داد که خانواده FE جذاب‌ترین قاتل پرچم‌دار "
            "بازار گوشی‌های میان‌رده است. این گوشی با طراحی لوکس از جنس شیشه و فریم آلومینیومی مقاوم، "
            "گواهی IP68 و رنگ‌های جذاب ظاهری مدرن و درعین‌حال مقاوم دارد. نمایشگر ۶.۷ اینچی Dynamic "
            "LTPO AMOLED 2X با نرخ نوسازی ۱۲۰ هرتز، روشنایی ۱۹۰۰ نیت و پشتیبانی از HDR10+، کیفیتی "
            "کم‌نظیر برای تماشای فیلم و اجرای بازی ارائه می‌دهد. قلب تپنده دستگاه پردازنده قدرتمند "
            "Exynos 2400 است که به همراه گرافیک Xclipse 940 عملکردی نزدیک به پرچم‌داران دارد. "
            "دوربین اصلی ۵۰ مگاپیکسلی، باتری قوی و قابلیت‌هایی مثل Samsung DeX و Circle to Search "
            "از دیگر نقاط قوت این مدل هستند.\n\nمنبع: صفحه محصول دیجی‌کالا dkp-20135132"
        ),
        "images": [
            "https://dkstatics-public.digikala.com/digikala-products/55582a9ac4add1b88050b458e7d490564b3ac4b6_1759667022.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/ea7dc93b62417d46c08176bf00d1093c13f0b32e_1759667022.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/e685a271510b2a7d3d8a35f79eb995a9e0e47cca_1764607711.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/3696bc624d46179c5af8682f7560dc6864c1f89e_1764607739.jpg",
        ],
    },
    "dk-18575915-galaxy-a56": {
        "model_name": "گوشی موبایل سامسونگ مدل Galaxy A56 دو سیم کارت ظرفیت 256 گیگابایت و رم 8 گیگابایت - ویتنام",
        "model_name_en": "Samsung Galaxy A56 Dual SIM Storage 256GB And 8GB RAM Mobile Phone - Vietnam",
        "color": "خاکستری روشن",
        "color_hex": "#9ca3af",
        "price": "145101600",
        "description": (
            "سامسونگ با Galaxy A56، میان‌رده‌ای را روانه بازار کرده است که در بسیاری از بخش‌ها با "
            "پرچم‌داران رقابت می‌کند. این گوشی با قاب پشتی و جلویی شیشه‌ای و فریم آلومینیومی، حس یک "
            "محصول لوکس را به‌خوبی منتقل می‌کند و با وزن متعادل ۱۹۸ گرمی و ضخامت ۷.۴ میلی‌متری، هم "
            "خوش‌دست است و هم با داشتن گواهی IP67 بدنه مستحکم و ضد آبی دارد. نمایشگر ۶.۷ اینچی Super "
            "AMOLED آن با نرخ نوسازی ۱۲۰ هرتز، روشنایی ۱۹۰۰ نیتی و پشتیبانی از HDR10+ تجربه بصری "
            "فوق‌العاده‌ای رقم می‌زند. در قلب A56 تراشه ۴ نانومتری قدرتمند سامسونگ قرار گرفته و "
            "دوربین اصلی ۵۰ مگاپیکسلی همراه با رم ۸ و حافظه ۲۵۶ گیگابایت نیازهای روزمره و نیمه‌حرفه‌ای "
            "را پوشش می‌دهد.\n\nمنبع: صفحه محصول دیجی‌کالا dkp-18575915"
        ),
        "images": [
            "https://dkstatics-public.digikala.com/digikala-products/abb89918836e519343bdad17448cda4adeff4d4e_1746028045.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/10a4450bf6882a6cf041d5f64d617d34f908f59c_1752427247.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/1f36893dd52378e597d14e5bd70c2f49abe9ccda_1752427247.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/ee19ab607f5fd9d36b11efb3c1a2c01ba54a5c51_1752427246.jpg",
        ],
    },
    "dk-18577783-galaxy-a36": {
        "model_name": "گوشی موبایل سامسونگ مدل Galaxy A36 دو سیم کارت ظرفیت 256 گیگابایت و رم 8 گیگابایت - ویتنام",
        "model_name_en": "Samsung Galaxy A36 Dual SIM Storage 256GB And 8GB RAM Mobile Phone - Vietnam",
        "color": "مشکی",
        "price": "123499000",
        "description": (
            "سامسونگ با معرفی Galaxy A36 در سال ۲۰۲۵، بار دیگر استاندارد جدیدی برای گوشی‌های میان‌رده "
            "تعریف کرده است. این گوشی با طراحی مدرن و کیفیت ساخت بالا، تجربه‌ای نزدیک به مدل‌های "
            "پرچم‌دار ارائه می‌دهد. بدنه‌ای شیشه‌ای با محافظت Gorilla Glass Victus+ در جلو و عقب، در "
            "کنار فریم پلاستیکی مقاوم و استاندارد IP67 برای مقاومت در برابر آب و گردوغبار، نشان می‌دهد "
            "که سامسونگ به جزئیات اهمیت ویژه‌ای داده است. نمایشگر ۶.۷ اینچی Super AMOLED با وضوح "
            "Full HD+ و نرخ نوسازی ۱۲۰ هرتز، یکی از بهترین بخش‌های این گوشی است و همراه با رم ۸ و "
            "حافظه ۲۵۶ گیگابایت، عملکرد روانی برای کار روزمره و بازی فراهم می‌کند.\n\n"
            "منبع: صفحه محصول دیجی‌کالا dkp-18577783"
        ),
        "images": [
            "https://dkstatics-public.digikala.com/digikala-products/6cd26d265db5b92dc3a8c1f24aeefe38f5474c08_1747563608.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/8651eff3abeb0eef2f94b01bb86cccb1f5c578cf_1755595756.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/77d461069e76c6216f9154b8d42ac81e0ce2b405_1755595756.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/d28f8d2cd5bf5c3725a9b37900e33b327a928ff3_1755431100.jpg",
        ],
    },
    "dk-20490714-galaxy-a17-4g": {
        "model_name": "گوشی موبایل سامسونگ مدل Galaxy A17 4G دو سیم کارت ظرفیت 128 گیگابایت و رم 6 گیگابایت - ویتنام",
        "model_name_en": "Samsung Galaxy A17 4G Dual SIM 128GB Storage And 6GB Ram Mobile Phone - Vietnam",
        "description": (
            "گوشی سامسونگ Galaxy A17 یکی از جدیدترین اعضای خانواده اقتصادی و میان‌رده سامسونگ است که "
            "با ترکیب طراحی ساده، نمایشگر باکیفیت و باتری قدرتمند به بازار آمده تا پاسخگوی نیاز "
            "کاربران روزمره باشد. این گوشی با بدنه‌ای خوش‌دست و وزن متعادل طراحی شده و در عین سادگی، "
            "حس مدرن و جوان‌پسندی دارد. نمایشگر ۶.۶ اینچی آن از نوع Super AMOLED با رزولوشن +FHD است "
            "که رنگ‌ها را زنده و شفاف نشان می‌دهد و تجربه‌ای روان برای تماشای فیلم یا وب‌گردی فراهم "
            "می‌کند. سامسونگ در این مدل از نرخ نوسازی ۹۰ هرتز بهره برده و دوربین اصلی ۵۰ مگاپیکسلی "
            "همراه با رم ۶ و حافظه ۱۲۸ گیگابایت، انتخاب مناسبی برای استفاده روزانه است.\n\n"
            "منبع: صفحه محصول دیجی‌کالا dkp-20490714"
        ),
        "images": [
            "https://dkstatics-public.digikala.com/digikala-products/68a4f680e47e209c5b090c5479004a3902342d07_1771839003.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/9f15990559388517cdbff318cfcb9dd0e5d24812_1759663197.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/5f6cd75b49fa8e0bb106fdc393921a1e93c1d4b6_1759663197.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/37e34c5d761878335bc51f17a0203bc25cb58fc0_1772008155.jpg",
        ],
    },
    "dk-20110012-galaxy-a07": {
        "model_name": "گوشی موبایل سامسونگ مدل Galaxy A07 دو سیم کارت ظرفیت 128 گیگابایت و رم 4 گیگابایت",
        "model_name_en": "Samsung Galaxy A07 Dual SIM Storage 128GB And 4GB RAM Mobile Phone",
        "description": (
            "گوشی سامسونگ Galaxy A07 بازیگر جدید سامسونگ در بازار گوشی‌های اقتصادی است که تلاش می‌کند "
            "امکانات زیادی را در بازه قیمتی پایین ارائه دهد. این گوشی به پردازنده مدیاتک Helio G99 "
            "مجهز است و تجربه‌ای روان در اجرای برنامه‌های روزمره و بازی‌های سبک فراهم می‌کند. صفحه "
            "نمایش ۶.۷ اینچی از نوع LCD با وضوح HD+ و نرخ نوسازی ۹۰ هرتز تعادل خوبی میان وضوح تصویر "
            "و مصرف انرژی ارائه می‌دهد. در بخش دوربین، Galaxy A07 یک ترکیب دوگانه دارد و با گواهی "
            "IP54 در برابر پاشش آب و گردوغبار مقاوم است. رم ۴ و حافظه ۱۲۸ گیگابایت این مدل را برای "
            "کاربران اقتصادی مناسب کرده است.\n\nمنبع: صفحه محصول دیجی‌کالا dkp-20110012"
        ),
        "images": [
            "https://dkstatics-public.digikala.com/digikala-products/69c8ee8dcb6d825fdb6de8a8515b2a45b4fb7a79_1763385430.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/4453850c2dae405aa6759f3fe5a4fa5a3f594048_1763385441.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/ad1fa2da3590f4fca4ec4c6adbbae5967900b92d_1763385446.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/3e4e4ea32f999dfccc805609016372196c5e536b_1763385455.jpg",
        ],
    },
    "dk-20127115-iphone-17": {
        "model_name": "گوشی موبایل اپل مدل iPhone 17 CH دو سیم کارت ظرفیت 256 گیگابایت و رم 8 گیگابایت - نات اکتیو",
        "model_name_en": "Apple iPhone 17 CH Dual SIM Storage 256GB And RAM 8GB Mobile Phone - Not Activated",
        "color": "بنفش",
        "color_hex": "#5b3a8c",
        "description": (
            "آیفون ۱۷ تازه‌ترین پرچمدار اپل است که با ترکیب طراحی زیبا، نمایشگر ارتقایافته و سخت‌افزار "
            "قوی، تجربه‌ای کامل‌تر از همیشه را ارائه می‌دهد. اپل با باریک‌تر کردن حاشیه‌ها، نمایشگر "
            "۶.۳ اینچی Super Retina XDR LTPO OLED را در بدنه‌ای جمع‌وجور جای داده است. این نمایشگر "
            "نرخ نوسازی تطبیقی ۱۲۰ هرتز، روشنایی خیره‌کننده ۳۰۰۰ نیت و پوشش ضدانعکاس دارد و حتی در "
            "زیر نور مستقیم خورشید مشکلی برای تماشای محتوای صفحه نمایش نخواهید داشت. قابلیت "
            "Always-On Display نیز در این نسل گسترش یافته و دوربین ۴۸ مگاپیکسلی همراه با رم ۸ و "
            "حافظه ۲۵۶ گیگابایت، عملکردی در سطح پرچم‌دار ارائه می‌کند. این نسخه CH و نات اکتیو است.\n\n"
            "منبع: صفحه محصول دیجی‌کالا dkp-20127115"
        ),
        "images": [
            "https://dkstatics-public.digikala.com/digikala-products/0a8fff942ea8ee0359edadad85daae399b0e357c_1763462145.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/06b8ea02eb1fc9e981b63fb6aa41a332ab038f9c_1763462149.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/b94bf3fc911f830f35aec53b7acae0f3f5392175_1763462153.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/c3af3b8483bdb18afa58bff7667c96f4cfcec1f3_1763462200.jpg",
        ],
    },
    "dk-21190850-redmi-note-15-4g": {
        "model_name": "گوشی موبایل شیائومی مدل Redmi Note 15 4G دو سیم کارت ظرفیت 256 گیگابایت و رم 8 گیگابایت",
        "model_name_en": "Xiaomi Redmi Note 15 4G Dual SIM Storage 256GB and RAM 8GB Mobile Phone",
        "description": (
            "گوشی Redmi Note 15 4G ادامه سری پرطرفدار نوت شیائومی است و پیش‌بینی می‌شود به یکی از "
            "پرفروش‌ترین‌ میان‌رده‌های سال ۲۰۲۶ تبدیل شود. این گوشی با تمرکز بر نمایشگر باکیفیت، "
            "باتری بسیار پرظرفیت و طراحی باریک وارد بازار شده است. با بدنه‌ای به ضخامت ۷.۹ میلی‌متر "
            "و وزن حدود ۱۸۴ گرم یک گوشی خوش‌دست است و در کنار گواهی IP64 در برابر گردوغبار و پاشش "
            "آب مقاوم است. نمایشگر ۶.۷۷ اینچی AMOLED با نرخ نوسازی ۱۲۰ هرتز و روشنایی فوق‌العاده "
            "۳۲۰۰ نیت، همراه با دوربین ۱۰۸ مگاپیکسلی و رم ۸ / حافظه ۲۵۶ گیگابایت، این مدل را برای "
            "کاربران میان‌رده جذاب کرده است.\n\nمنبع: صفحه محصول دیجی‌کالا dkp-21190850"
        ),
        "images": [
            "https://dkstatics-public.digikala.com/digikala-products/8f4c60af446ea82cd1ef27e1f182c94afaf0a990_1771749697.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/9d247cd945e70a9ff2de759ca8e14d782df495cf_1770735632.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/344fa97a9529d68be3ca0d93927f86e1e8195139_1770735649.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/d5193cf9aae4eb9defb213d03dcdb72f177a73cc_1770735657.jpg",
        ],
    },
    "dk-20433985-poco-c85-4g": {
        "model_name": "گوشی موبایل شیائومی مدل Poco C85 4G دو سیم کارت ظرفیت 256 گیگابایت و رم 8 گیگابایت",
        "model_name_en": "Xiaomi Poco C85 4G Dual Sim 256GB Storage and 8GB Ram Mobile Phone",
        "color": "بنفش",
        "color_hex": "#5b3a8c",
        "price": "64920300",
        "description": (
            "گوشی Poco C85 جدیدترین عضو اقتصادی از خانواده پوکو است که در عین حفظ قیمت بسیار مناسب، "
            "امکاناتی در حد میان‌رده‌ها ارائه می‌دهد. این گوشی با طراحی ساده اما خوش‌دست و بدنه‌ای "
            "مقاوم در برابر پاشش آب با استاندارد IP64 عرضه شده و با ضخامت ۸ میلی‌متری و وزن ۲۰۵ "
            "گرمی، ترکیب مناسبی از استحکام و راحتی را ارائه می‌کند. نمایشگر ۶.۹ اینچی IPS LCD با "
            "نرخ نوسازی ۱۲۰ هرتز و روشنایی ۸۱۰ نیتی، تجربه‌ای روان و شفاف را برای استفاده روزمره و "
            "تماشای محتوا فراهم می‌کند. قلب تپنده Poco C85 تراشه MediaTek است و رم ۸ همراه حافظه "
            "۲۵۶ گیگابایت فضای کافی برای اپلیکیشن‌ها و فایل‌ها فراهم می‌کند.\n\n"
            "منبع: صفحه محصول دیجی‌کالا dkp-20433985"
        ),
        "images": [
            "https://dkstatics-public.digikala.com/digikala-products/e5ceedb39851fcc2e8d180781cc1ea3ae900c349_1767804382.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/66ae5c82aa591db1460afc22e5b6dd8f9237ed61_1762957426.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/fe48aec7f9316e4ac607fefa8bcd814054e21058_1762948622.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/972f397b37cd7be684945997c5f711303f6fca57_1767804393.jpg",
        ],
    },
    "dk-17580036-redmi-note-14-4g": {
        "model_name": "گوشی موبایل شیائومی مدل Redmi Note 14 4G دو سیم کارت ظرفیت 256 گیگابایت و رم 8 گیگابایت",
        "model_name_en": "Xiaomi Redmi Note 14 4G Dual SIM Storage 256GB And RAM 8GB Mobile Phone",
        "color": "آبی",
        "description": (
            "شیائومی Redmi Note 14 4G یکی از جدیدترین گوشی‌های سری نوت شیائومی است که همواره از "
            "پرفروش‌ترین سری‌های شیائومی بوده‌اند. این موبایل که در ژانویه ۲۰۲۵ معرفی شد، با ابعاد "
            "۱۶۳.۳x۷۶.۶x۸.۲ میلی‌متر و وزن ۱۹۶.۵ گرم طراحی‌ای زیبا و ارگونومیکی دارد. از طرفی با "
            "مقاومت در برابر پاشش آب و گرد و غبار و داشتن استاندارد IP54 در شرایط مختلف دوام و "
            "پایداری بیشتری ارائه می‌دهد. صفحه ‌نمایش ۶.۶۷ اینچی AMOLED با نرخ بروزرسانی ۱۲۰ هرتز "
            "و روشنایی ۱۸۰۰ نیت، نمایش تصاویری زنده و شفاف را تضمین می‌کند. دوربین ۱۰۸ مگاپیکسلی "
            "همراه با رم ۸ و حافظه ۲۵۶ گیگابایت، این گوشی را به گزینه‌ای قوی در میان‌رده‌ها تبدیل "
            "کرده است.\n\nمنبع: صفحه محصول دیجی‌کالا dkp-17580036"
        ),
        "images": [
            "https://dkstatics-public.digikala.com/digikala-products/c0a7ce006d11c222bce16bd3cdd8d79aeb6689bc_1738134271.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/88157b793d6917465ea6e47f66d3c23a0cd42fd2_1751272745.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/e2af2084a89c11d4d90ddb371cc45d494584f531_1740568724.jpg",
            "https://dkstatics-public.digikala.com/digikala-products/93b40fc964c166461bb01892c7275bc1f456972c_1740568724.jpg",
        ],
    },
}


def replace_images(listing: Listing, urls: list[str]) -> int:
    if not urls:
        return listing.images.count()
    ListingImage.objects.filter(listing=listing).delete()
    count = 0
    for order, url in enumerate(urls, start=1):
        try:
            payload = download(url)
        except Exception as exc:  # noqa: BLE001
            print(f"  skip {url}: {exc}")
            continue
        image = ListingImage(listing=listing, sort_order=order)
        image.image.save(f"{listing.slug}-{order}.jpg", ContentFile(payload), save=True)
        count += 1
    return count


def main() -> None:
    for key, item in DATA.items():
        dkp_match = re.search(r"(\d{5,})", key)
        dkp = dkp_match.group(1) if dkp_match else key
        listing = (
            Listing.objects.filter(description__contains=f"dkp-{dkp}").first()
            or Listing.objects.filter(slug__contains=dkp).first()
        )
        if listing is None:
            print("missing", key, flush=True)
            continue
        with transaction.atomic():
            listing.model_name = item["model_name"]
            if "model_name_en" in item:
                listing.model_name_en = item["model_name_en"]
            listing.description = item["description"]
            if "color" in item:
                listing.color = item["color"]
            if "color_hex" in item:
                listing.color_hex = item["color_hex"]
            if "price" in item:
                listing.price = item["price"]
            assign_listing_slug(listing)
            listing.save()
        urls = item.get("images") or []
        if urls:
            print(f"saving images for {listing.slug}...", flush=True)
            img_count = replace_images(listing, urls)
        else:
            img_count = listing.images.count()
        print(f"updated {listing.slug} images={img_count}", flush=True)


if __name__ == "__main__":
    main()
