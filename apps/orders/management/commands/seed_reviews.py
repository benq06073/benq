from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.management.commands.seed_demo import DEMO_PASSWORD
from apps.catalog.models import Listing
from apps.orders.models import Order, OrderItem, SellerReview

# Demo buyers are recognisable by phone number so they can be removed safely.
DEMO_BUYERS = [
    ("09125000001", "خریدار", "نمونه یک"),
    ("09125000002", "خریدار", "نمونه دو"),
    ("09125000003", "خریدار", "نمونه سه"),
]

REVIEW_POOL = [
    (5, "گوشی دقیقاً مطابق توضیحات آگهی بود. ارسال سریع و بسته‌بندی مناسب."),
    (5, "برخورد فروشنده محترمانه بود و به همه سؤال‌هایم پاسخ داد."),
    (4, "کیفیت گوشی خوب بود، فقط ارسال کمی دیرتر از قول داده‌شده رسید."),
    (4, "باتری و ظاهر گوشی مثل عکس‌ها بود. خرید راحتی داشتم."),
    (5, "قیمت منصفانه بود و رجیستری هم مشکلی نداشت."),
    (3, "گوشی سالم بود، ولی لوازم همراه کامل نبود."),
    (5, "نسبت به قیمت راضی هستم و خرید از این فروشنده را پیشنهاد می‌کنم."),
    (4, "همه‌چیز طبق توافق بود. ممنون از همکاری."),
]


class Command(BaseCommand):
    help = "ساخت نظر و امتیاز نمونه برای فروشندگان (فقط محیط توسعه). با --remove پاک می‌شود."

    def add_arguments(self, parser):
        parser.add_argument(
            "--remove",
            action="store_true",
            help="حذف سفارش‌ها، نظرها و خریداران نمونه‌ای که این دستور ساخته است.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_reviews فقط وقتی DEBUG روشن است اجرا می‌شود.")
        if options["remove"]:
            self.remove()
        else:
            self.create()

    @transaction.atomic
    def remove(self):
        phones = [phone for phone, _first, _last in DEMO_BUYERS]
        orders = Order.objects.filter(buyer__phone__in=phones)
        order_count = orders.count()
        orders.delete()  # items, payments and reviews are removed with the order
        user_count, _ = User.objects.filter(phone__in=phones, role=User.Role.BUYER).delete()
        self.stdout.write(f"{order_count} سفارش نمونه و {user_count} خریدار نمونه حذف شد.")

    @transaction.atomic
    def create(self):
        buyers = []
        for phone, first_name, last_name in DEMO_BUYERS:
            buyer = User.objects.filter(phone=phone).first()
            if buyer is None:
                buyer = User.objects.create_user(
                    phone=phone,
                    password=DEMO_PASSWORD,
                    role=User.Role.BUYER,
                    first_name=first_name,
                    last_name=last_name,
                )
            buyers.append(buyer)

        listings_by_seller = {}
        for listing in Listing.objects.public().order_by("id"):
            listings_by_seller.setdefault(listing.seller, []).append(listing)

        created_reviews = 0
        for seller_index, (seller, listings) in enumerate(listings_by_seller.items()):
            for buyer_index, buyer in enumerate(buyers):
                if SellerReview.objects.filter(buyer=buyer, seller=seller).exists():
                    continue
                listing = listings[buyer_index % len(listings)]
                rating, comment = REVIEW_POOL[(seller_index * len(buyers) + buyer_index) % len(REVIEW_POOL)]
                now = timezone.now()
                order = Order.objects.create(
                    buyer=buyer,
                    status=Order.Status.PAID,
                    total=listing.price,
                    recipient_name="خریدار نمونه",
                    phone=buyer.phone,
                    city=listing.city,
                    address="داده نمونه برای تست امتیازدهی",
                    paid_at=now,
                )
                # listing=None on purpose: demo orders must not reserve or mark real listings sold.
                OrderItem.objects.create(
                    order=order,
                    listing=None,
                    seller=seller,
                    title=str(listing),
                    price=listing.price,
                )
                SellerReview.objects.create(
                    order=order,
                    seller=seller,
                    buyer=buyer,
                    rating=rating,
                    comment=comment,
                )
                created_reviews += 1

        self.stdout.write(
            f"{created_reviews} نظر نمونه برای {len(listings_by_seller)} فروشنده ساخته شد. "
            f"رمز خریداران نمونه: {DEMO_PASSWORD}"
        )
