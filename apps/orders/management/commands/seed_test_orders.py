"""Test orders for exercising the panel dashboard/reports (development only).

Creates clearly-marked orders (admin_note starts with MARKER) spread over
previous Jalali months and recent days, with every order/shipping status.
Run again to rebuild them, or pass --remove to delete them all. Real
listings and existing orders are never touched: items keep title/seller
snapshots with listing=None, exactly like the demo review seed data.
"""

from datetime import datetime, time, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Listing
from apps.orders.models import Order, OrderItem, Payment, ShippingEvent

MARKER = "TESTDATA-1405"
BUYER_PHONES = ["09125000001", "09125000002", "09125000003", "09120000099"]
CITIES = ["تهران", "اصفهان", "مشهد", "شیراز", "کرج", "تبریز"]

# Paid-order days: Azar/Aban 1404, then Mordad..Azar 1405 up to today.
PAID_DAYS = [
    (2025, 11, 25), (2025, 12, 10),
    (2026, 7, 28), (2026, 8, 15), (2026, 8, 28), (2026, 9, 5), (2026, 9, 18),
    (2026, 9, 25), (2026, 10, 2), (2026, 10, 9), (2026, 10, 15), (2026, 10, 20),
    (2026, 10, 26), (2026, 10, 30), (2026, 11, 4), (2026, 11, 9), (2026, 11, 14), (2026, 11, 19),
    (2026, 11, 24), (2026, 11, 26), (2026, 11, 28), (2026, 11, 30),
    (2026, 12, 2), (2026, 12, 2),
    (2026, 12, 3), (2026, 12, 3), (2026, 12, 3),
]
SHIPPING_CYCLE = [
    Order.ShippingStatus.DELIVERED,
    Order.ShippingStatus.SHIPPED,
    Order.ShippingStatus.PROCESSING,
    Order.ShippingStatus.DELIVERED,
    Order.ShippingStatus.PENDING,
    Order.ShippingStatus.DELIVERED,
    Order.ShippingStatus.SHIPPED,
    Order.ShippingStatus.RETURNED,
    Order.ShippingStatus.PROCESSING,
]
# (status, created day) for orders that never completed payment.
UNPAID = [
    (Order.Status.PENDING_PAYMENT, (2026, 12, 2)),
    (Order.Status.PENDING_PAYMENT, (2026, 12, 3)),
    (Order.Status.PENDING_PAYMENT, (2026, 12, 3)),
    (Order.Status.EXPIRED, (2026, 11, 28)),
    (Order.Status.EXPIRED, (2026, 12, 1)),
    (Order.Status.CANCELED, (2026, 11, 25)),
    (Order.Status.CANCELED, (2026, 12, 2)),
    (Order.Status.CONFLICT, (2026, 12, 1)),
]
REFUNDED_DAYS = [(2026, 10, 5), (2026, 11, 10), (2026, 11, 28)]


def _at(day, hour=11, minute=0):
    return timezone.make_aware(datetime.combine(day, time(hour, minute)))


class Command(BaseCommand):
    help = "ساخت سفارش‌های تستی برای داشبورد و گزارش‌ها (فقط محیط توسعه). با --remove پاک می‌شود."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true", help="حذف همه سفارش‌های تستی ساخته‌شده با این دستور.")

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_test_orders فقط وقتی DEBUG روشن است اجرا می‌شود.")

        removed, _ = Order.objects.filter(admin_note__startswith=MARKER).delete()
        if options["remove"]:
            self.stdout.write(self.style.SUCCESS(f"{removed} سفارش تستی حذف شد."))
            return

        buyers = list(User.objects.filter(phone__in=BUYER_PHONES))
        listings = list(Listing.objects.filter(status=Listing.Status.PUBLISHED).select_related("brand", "seller").order_by("id"))
        admin = User.objects.filter(is_staff=True).order_by("id").first()
        if len(buyers) < 2 or not listings:
            raise CommandError("خریدار نمونه یا آگهی منتشرشده پیدا نشد؛ اول seed_demo را اجرا کنید.")

        today = timezone.localdate()
        seq = 0

        def make_order(buyer, created_at, **fields):
            nonlocal seq
            seq += 1
            first = listings[seq % len(listings)]
            items = [(first, int(first.price))]
            if seq % 5 == 4:
                second = listings[(seq + 3) % len(listings)]
                items.append((second, int(second.price)))
            subtotal = sum(price for _listing, price in items)
            discount = 500_000 if seq % 6 == 5 else 0
            name = f"{buyer.first_name} {buyer.last_name}".strip() or "خریدار"
            order = Order.objects.create(
                buyer=buyer,
                recipient_name=f"{name} (تستی)",
                phone=buyer.phone,
                city=CITIES[seq % len(CITIES)],
                address="نشانی تستی، خیابان نمونه، پلاک ۱",
                total=subtotal - discount,
                discount_amount=discount,
                admin_note=f"{MARKER} | سفارش تستی {seq} برای تست داشبورد و گزارش‌ها",
                **fields,
            )
            for listing, price in items:
                OrderItem.objects.create(
                    order=order, listing=None, seller=listing.seller,
                    title=f"{listing.brand.name} {listing.model_name}", price=price,
                )
            Order.objects.filter(pk=order.pk).update(created_at=created_at, updated_at=created_at)
            return order

        def add_payment(order, status, when):
            payment = Payment.objects.create(
                order=order, gateway="درگاه تستی", authority=f"TEST{order.pk:08d}",
                ref_id=f"REF-TEST-{order.pk:04d}", amount=order.total, status=status,
            )
            Payment.objects.filter(pk=payment.pk).update(created_at=when, updated_at=when)

        def add_shipping_events(order):
            chain = [(Order.ShippingStatus.PROCESSING, order.paid_at + timedelta(hours=2))]
            if order.shipping_status in (Order.ShippingStatus.SHIPPED, Order.ShippingStatus.DELIVERED, Order.ShippingStatus.RETURNED):
                chain.append((Order.ShippingStatus.SHIPPED, order.paid_at + timedelta(days=1)))
            if order.shipping_status == Order.ShippingStatus.DELIVERED:
                chain.append((Order.ShippingStatus.DELIVERED, order.paid_at + timedelta(days=3)))
            if order.shipping_status == Order.ShippingStatus.RETURNED:
                chain.append((Order.ShippingStatus.RETURNED, order.paid_at + timedelta(days=5)))
            for status, when in chain:
                event = ShippingEvent.objects.create(
                    order=order, status=status,
                    tracking_code=order.tracking_code if status != Order.ShippingStatus.PROCESSING else "",
                    note="رویداد تستی", created_by=admin,
                )
                ShippingEvent.objects.filter(pk=event.pk).update(created_at=when)

        with transaction.atomic():
            for i, (y, m, d) in enumerate(PAID_DAYS):
                from datetime import date as _date

                day = _date(y, m, d)
                paid_at = _at(day, hour=9 + (i % 10), minute=(i * 17) % 60)
                if day == today:
                    shipping = [Order.ShippingStatus.PENDING, Order.ShippingStatus.PROCESSING, Order.ShippingStatus.SHIPPED][i % 3]
                elif day == today - timedelta(days=1):
                    shipping = [Order.ShippingStatus.PROCESSING, Order.ShippingStatus.SHIPPED][i % 2]
                else:
                    shipping = SHIPPING_CYCLE[i % len(SHIPPING_CYCLE)]
                shipped_at = paid_at + timedelta(days=1) if shipping in (
                    Order.ShippingStatus.SHIPPED, Order.ShippingStatus.DELIVERED, Order.ShippingStatus.RETURNED) else None
                order = make_order(
                    buyers[i % len(buyers)], paid_at - timedelta(hours=2),
                    status=Order.Status.PAID, paid_at=paid_at, shipping_status=shipping,
                    tracking_code=f"TRK-TEST-{i + 1:03d}" if shipped_at else "",
                    shipped_at=shipped_at,
                    delivered_at=paid_at + timedelta(days=3) if shipping == Order.ShippingStatus.DELIVERED else None,
                )
                add_payment(order, Payment.Status.SUCCEEDED, paid_at)
                if shipping != Order.ShippingStatus.PENDING:
                    add_shipping_events(order)

            for i, (y, m, d) in enumerate(REFUNDED_DAYS):
                from datetime import date as _date

                paid_at = _at(_date(y, m, d), hour=12, minute=15)
                order = make_order(
                    buyers[(i + 1) % len(buyers)], paid_at - timedelta(hours=3),
                    status=Order.Status.REFUNDED, paid_at=paid_at,
                    shipping_status=Order.ShippingStatus.RETURNED if i == 0 else Order.ShippingStatus.PENDING,
                )
                add_payment(order, Payment.Status.SUCCEEDED, paid_at)

            for i, (status, (y, m, d)) in enumerate(UNPAID):
                from datetime import date as _date

                created_at = _at(_date(y, m, d), hour=10 + (i % 6), minute=30)
                order = make_order(buyers[(i + 2) % len(buyers)], created_at, status=status)
                if status == Order.Status.EXPIRED and i % 2 == 0:
                    add_payment(order, Payment.Status.FAILED, created_at + timedelta(minutes=5))
                if status == Order.Status.PENDING_PAYMENT and i == 0:
                    add_payment(order, Payment.Status.PENDING, created_at + timedelta(minutes=3))

        counts = Order.objects.filter(admin_note__startswith=MARKER).values("status").annotate(total=Count("id")).order_by("status")
        summary = {row["status"]: row["total"] for row in counts}
        self.stdout.write(self.style.SUCCESS(f"سفارش‌های تستی ساخته شد: {summary}"))
        self.stdout.write("برای حذف همه: python manage.py seed_test_orders --remove")
