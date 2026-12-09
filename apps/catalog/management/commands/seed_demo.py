from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Brand, Listing
from apps.catalog.slugs import assign_listing_slug, temporary_listing_slug
from apps.shops.models import Shop

DEMO_PASSWORD = "Benq-demo-1404"

BRANDS = [
    ("Apple", "apple", "apple", 1),
    ("Samsung", "samsung", "samsung", 2),
    ("Xiaomi", "xiaomi", "xiaomi", 3),
    ("Google", "google", "other", 4),
    ("Nothing", "nothing", "other", 5),
    ("Huawei", "huawei", "other", 6),
]

LISTINGS = [
    {
        "slug": "demo-iphone-13-128",
        "seller": "09121000001",
        "shop": None,
        "brand": "apple",
        "model_name": "iPhone 13",
        "storage_gb": 128,
        "ram_gb": 4,
        "color": "مشکی",
        "color_hex": "#1c1c1e",
        "condition": Listing.Condition.LIKE_NEW,
        "battery_health": 87,
        "repair_status": Listing.RepairStatus.ORIGINAL,
        "registry_status": Listing.RegistryStatus.REGISTERED,
        "accessories": "جعبه و کابل",
        "price": 38500000,
        "city": "تهران",
        "description": "باتری ۸۷ درصد است و بدنه خط عمیق ندارد. گوشی باز نشده و فقط کابل و جعبه همراه آن است.",
        "hours_ago": 3,
        "featured": True,
        "status": Listing.Status.PUBLISHED,
    },
    {
        "slug": "demo-iphone-15-256",
        "seller": "09123000001",
        "shop": "hamrah-kala",
        "brand": "apple",
        "model_name": "iPhone 15",
        "storage_gb": 256,
        "ram_gb": 6,
        "color": "آبی",
        "color_hex": "#1d4e89",
        "condition": Listing.Condition.GOOD,
        "battery_health": 96,
        "repair_status": Listing.RepairStatus.ORIGINAL,
        "registry_status": Listing.RegistryStatus.REGISTERED,
        "accessories": "جعبه",
        "price": 74500000,
        "city": "اصفهان",
        "description": "فروش حضوری در اصفهان. باتری ۹۶ درصد و رجیستر شده. خط ریز دور قاب با نور مشخص می‌شود.",
        "hours_ago": 6,
        "featured": False,
        "status": Listing.Status.PUBLISHED,
    },
    {
        "slug": "demo-iphone-12-64",
        "seller": "09121000002",
        "shop": None,
        "brand": "apple",
        "model_name": "iPhone 12",
        "storage_gb": 64,
        "ram_gb": 4,
        "color": "سفید",
        "color_hex": "#f4f4f5",
        "condition": Listing.Condition.FAIR,
        "battery_health": 79,
        "repair_status": Listing.RepairStatus.REPAIRED,
        "registry_status": Listing.RegistryStatus.REGISTERED,
        "accessories": "کابل",
        "price": 27500000,
        "city": "کرج",
        "description": "باتری یک‌بار تعویض شده و سلامت فعلی ۷۹ درصد است. خط روی قاب پشتی دیده می‌شود. رجیستر شده است.",
        "hours_ago": 12,
        "featured": False,
        "status": Listing.Status.PUBLISHED,
    },
    {
        "slug": "demo-galaxy-s23-256",
        "seller": "09123000002",
        "shop": "vanak-mobile",
        "brand": "samsung",
        "model_name": "Galaxy S23",
        "storage_gb": 256,
        "ram_gb": 8,
        "color": "سبز",
        "color_hex": "#1f7a4d",
        "condition": Listing.Condition.LIKE_NEW,
        "battery_health": 91,
        "repair_status": Listing.RepairStatus.ORIGINAL,
        "registry_status": Listing.RegistryStatus.REGISTERED,
        "accessories": "جعبه و شارژر",
        "price": 31200000,
        "city": "تهران",
        "description": "نسخه ۲۵۶ گیگابایت، بدون تعمیر و با شارژر اصلی. قاب و گلس از ابتدا روی گوشی بوده است.",
        "hours_ago": 8,
        "featured": True,
        "status": Listing.Status.PUBLISHED,
    },
    {
        "slug": "demo-galaxy-a54-128",
        "seller": "09121000002",
        "shop": None,
        "brand": "samsung",
        "model_name": "Galaxy A54",
        "storage_gb": 128,
        "ram_gb": 8,
        "color": "بنفش",
        "color_hex": "#5b3a8c",
        "condition": Listing.Condition.GOOD,
        "battery_health": 88,
        "repair_status": Listing.RepairStatus.ORIGINAL,
        "registry_status": Listing.RegistryStatus.REGISTERED,
        "accessories": "کابل",
        "price": 12400000,
        "city": "مشهد",
        "description": "کارکرد معمولی، بدون ضربه جدی. سلامت باتری ۸۸ درصد و رجیستری فعال است.",
        "hours_ago": 18,
        "featured": False,
        "status": Listing.Status.PUBLISHED,
    },
    {
        "slug": "demo-galaxy-s21-fe-128",
        "seller": "09121000001",
        "shop": None,
        "brand": "samsung",
        "model_name": "Galaxy S21 FE",
        "storage_gb": 128,
        "ram_gb": 6,
        "color": "آبی",
        "color_hex": "#1d4e89",
        "condition": Listing.Condition.GOOD,
        "battery_health": 84,
        "repair_status": Listing.RepairStatus.ORIGINAL,
        "registry_status": Listing.RegistryStatus.REGISTERED,
        "accessories": "گارد",
        "price": 16800000,
        "city": "شیراز",
        "description": "صفحه بدون سوختگی است. فقط گارد همراه گوشی داده می‌شود و جعبه موجود نیست.",
        "hours_ago": 26,
        "featured": False,
        "status": Listing.Status.PUBLISHED,
    },
    {
        "slug": "demo-xiaomi-13t-256",
        "seller": "09121000001",
        "shop": None,
        "brand": "xiaomi",
        "model_name": "13T",
        "storage_gb": 256,
        "ram_gb": 12,
        "color": "مشکی",
        "color_hex": "#1c1c1e",
        "condition": Listing.Condition.GOOD,
        "battery_health": 90,
        "repair_status": Listing.RepairStatus.ORIGINAL,
        "registry_status": Listing.RegistryStatus.REGISTERED,
        "accessories": "جعبه و گارد",
        "price": 18900000,
        "city": "تبریز",
        "description": "رم ۱۲ و حافظه ۲۵۶. بدنه سالم است و فقط سایش خیلی کم کنار فریم دیده می‌شود.",
        "hours_ago": 30,
        "featured": False,
        "status": Listing.Status.PUBLISHED,
    },
    {
        "slug": "demo-redmi-note-13-128",
        "seller": "09123000001",
        "shop": "hamrah-kala",
        "brand": "xiaomi",
        "model_name": "Redmi Note 13",
        "storage_gb": 128,
        "ram_gb": 8,
        "color": "آبی",
        "color_hex": "#1d4e89",
        "condition": Listing.Condition.LIKE_NEW,
        "battery_health": 98,
        "repair_status": Listing.RepairStatus.ORIGINAL,
        "registry_status": Listing.RegistryStatus.REGISTERED,
        "accessories": "جعبه، کابل و گارد",
        "price": 9200000,
        "city": "اهواز",
        "description": "کم‌کارکرد و نزدیک به نو. لوازم اصلی داخل جعبه موجود است و رجیستر شده.",
        "hours_ago": 15,
        "featured": False,
        "status": Listing.Status.PUBLISHED,
    },
    {
        "slug": "demo-pixel-8-128",
        "seller": "09121000002",
        "shop": None,
        "brand": "google",
        "model_name": "Pixel 8",
        "storage_gb": 128,
        "ram_gb": 8,
        "color": "مشکی",
        "color_hex": "#1c1c1e",
        "condition": Listing.Condition.GOOD,
        "battery_health": 93,
        "repair_status": Listing.RepairStatus.ORIGINAL,
        "registry_status": Listing.RegistryStatus.NOT_REGISTERED,
        "accessories": "کابل",
        "price": 26800000,
        "city": "تهران",
        "description": "گوشی سالم است اما رجیستر نشده. پیش از خرید، وضعیت رجیستری را دوباره استعلام کنید.",
        "hours_ago": 40,
        "featured": False,
        "status": Listing.Status.PUBLISHED,
    },
    {
        "slug": "demo-nothing-phone-2-256",
        "seller": "09123000002",
        "shop": "vanak-mobile",
        "brand": "nothing",
        "model_name": "Phone (2)",
        "storage_gb": 256,
        "ram_gb": 12,
        "color": "سفید",
        "color_hex": "#f4f4f5",
        "condition": Listing.Condition.LIKE_NEW,
        "battery_health": 94,
        "repair_status": Listing.RepairStatus.ORIGINAL,
        "registry_status": Listing.RegistryStatus.REGISTERED,
        "accessories": "جعبه و کابل",
        "price": 21400000,
        "city": "کرج",
        "description": "نسخه ۲۵۶ گیگابایت با Glyph سالم. بدون تعمیر، رجیستر شده و همراه جعبه.",
        "hours_ago": 9,
        "featured": True,
        "status": Listing.Status.PUBLISHED,
    },
    {
        "slug": "demo-galaxy-a15-pending",
        "seller": "09121000001",
        "shop": None,
        "brand": "samsung",
        "model_name": "Galaxy A15",
        "storage_gb": 128,
        "ram_gb": 6,
        "color": "سبز",
        "color_hex": "#1f7a4d",
        "condition": Listing.Condition.GOOD,
        "battery_health": 97,
        "repair_status": Listing.RepairStatus.ORIGINAL,
        "registry_status": Listing.RegistryStatus.REGISTERED,
        "accessories": "کابل",
        "price": 7800000,
        "city": "قم",
        "description": "این آگهی نمونه در صف بررسی است و تا پیش از تأیید مدیریت در سایت دیده نمی‌شود.",
        "hours_ago": 1,
        "featured": False,
        "status": Listing.Status.PENDING,
    },
]


class Command(BaseCommand):
    help = "داده نمونه محلی برای توسعه BENQ. روی سرور تولید اجرا نکنید."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo فقط وقتی DEBUG روشن است اجرا می‌شود.")
        if Listing.objects.filter(model_name="iPhone 13", storage_gb=128).exists():
            self.stdout.write("داده نمونه از قبل وجود دارد.")
            return

        now = timezone.now()
        with transaction.atomic():
            brands = {}
            for name, slug, group, order in BRANDS:
                brand, _created = Brand.objects.get_or_create(
                    slug=slug,
                    defaults={"name": name, "group": group, "sort_order": order},
                )
                brands[slug] = brand

            users = {
                "09120000000": self._user("09120000000", "مدیر", "BENQ", "تهران", User.Role.BUYER, True),
                "09121000001": self._user("09121000001", "فروشنده", "شخصی", "تهران", User.Role.PERSONAL, False),
                "09121000002": self._user("09121000002", "فروشنده", "شخصی", "مشهد", User.Role.PERSONAL, False),
                "09123000001": self._user("09123000001", "مدیر", "فروشگاه", "اصفهان", User.Role.SHOP, False),
                "09123000002": self._user("09123000002", "مدیر", "فروشگاه", "تهران", User.Role.SHOP, False),
                "09123000003": self._user("09123000003", "مدیر", "فروشگاه", "شیراز", User.Role.SHOP, False),
            }
            shops = {
                "hamrah-kala": self._shop(
                    users["09123000001"],
                    "همراه کالا",
                    "hamrah-kala",
                    "اصفهان",
                    "فروشگاه موبایل در اصفهان. قیمت هر آگهی کنار مشخصات نوشته شده است.",
                    Shop.Status.APPROVED,
                ),
                "vanak-mobile": self._shop(
                    users["09123000002"],
                    "موبایل سنتر ونک",
                    "vanak-mobile",
                    "تهران",
                    "فروشگاه تهران برای گوشی کارکرده، با موجودی قابل مشاهده در صفحه فروشگاه.",
                    Shop.Status.APPROVED,
                ),
                "mobile-parsian": self._shop(
                    users["09123000003"],
                    "موبایل پارسیان",
                    "mobile-parsian",
                    "شیراز",
                    "درخواست این فروشگاه هنوز در صف تأیید مدیریت است.",
                    Shop.Status.PENDING,
                ),
            }

            for item in LISTINGS:
                published_at = None
                if item["status"] == Listing.Status.PUBLISHED:
                    published_at = now - timedelta(hours=item["hours_ago"])
                listing = Listing.objects.create(
                    seller=users[item["seller"]],
                    shop=shops[item["shop"]] if item["shop"] else None,
                    brand=brands[item["brand"]],
                    model_name=item["model_name"],
                    model_name_en=item["model_name"],
                    slug=temporary_listing_slug(),
                    storage_gb=item["storage_gb"],
                    ram_gb=item["ram_gb"],
                    color=item["color"],
                    color_hex=item["color_hex"],
                    condition=item["condition"],
                    battery_health=item["battery_health"],
                    repair_status=item["repair_status"],
                    registry_status=item["registry_status"],
                    accessories=item["accessories"],
                    price=item["price"],
                    city=item["city"],
                    description=item["description"],
                    seller_kind=Listing.SellerKind.SHOP if item["shop"] else Listing.SellerKind.PERSONAL,
                    status=item["status"],
                    is_featured=item["featured"],
                    published_at=published_at,
                )
                assign_listing_slug(listing)
                listing.save(update_fields=["slug"])
                if published_at:
                    Listing.objects.filter(pk=listing.pk).update(created_at=published_at)

        self.stdout.write(self.style.SUCCESS("داده نمونه ساخته شد."))
        self.stdout.write(f"رمز همه حساب‌های نمونه: {DEMO_PASSWORD}")
        self.stdout.write("مدیر: 09120000000")
        self.stdout.write("فروشنده شخصی: 09121000001 و 09121000002")
        self.stdout.write("فروشگاه تأییدشده: 09123000001 و 09123000002")
        self.stdout.write("فروشگاه در انتظار تأیید: 09123000003")

    def _user(self, phone, first_name, last_name, city, role, is_admin):
        user, created = User.objects.get_or_create(
            phone=phone,
            defaults={
                "first_name": first_name,
                "last_name": last_name,
                "city": city,
                "role": role,
                "is_staff": is_admin,
                "is_superuser": is_admin,
            },
        )
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save()
        return user

    def _shop(self, owner, name, slug, city, description, status):
        shop, _created = Shop.objects.get_or_create(
            owner=owner,
            defaults={
                "name": name,
                "slug": slug,
                "city": city,
                "phone": owner.phone,
                "description": description,
                "status": status,
            },
        )
        return shop
