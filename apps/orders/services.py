"""Business rules for cart checkout, reservations and payment finalization.

Reservation model: an order in PENDING_PAYMENT or PAID reserves its listings.
Pending orders expire after PENDING_PAYMENT_TTL and release their listings.
"""

from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import Listing
from apps.core.templatetags.benq import fa_price
from apps.orders.models import (
    PENDING_PAYMENT_TTL,
    CartItem,
    Coupon,
    Order,
    OrderItem,
    Payment,
    ShippingEvent,
)
from apps.orders.payments import GatewayVerification, PaymentError, callback_url, get_gateway

ACTIVE_ORDER_STATUSES = [Order.Status.PENDING_PAYMENT, Order.Status.PAID]

COUPON_FAILURE_LIMIT = 10
COUPON_FAILURE_WINDOW = 60 * 60


class CheckoutError(Exception):
    pass


class CouponError(CheckoutError):
    """The coupon cannot be applied; the message is safe to show to the buyer."""


class OrderActionError(Exception):
    """A staff action on an order is not allowed in its current state."""


def coupon_use_count(coupon, user=None):
    """Orders that currently hold a use of the coupon (pending or paid; expired/canceled ones free it)."""
    queryset = Order.objects.filter(coupon=coupon, status__in=ACTIVE_ORDER_STATUSES)
    if user is not None:
        queryset = queryset.filter(buyer=user)
    return queryset.count()


def apply_coupon(user, code, subtotal, *, lock=False):
    """Validate a coupon for this buyer and return (coupon, discount). Raises CouponError."""
    failure_key = f"coupon-failures:{user.pk}"
    if cache.get(failure_key, 0) >= COUPON_FAILURE_LIMIT:
        raise CouponError("تعداد تلاش‌های ناموفق زیاد است. کمی بعد دوباره امتحان کنید.")

    code = (code or "").strip().upper()
    queryset = Coupon.objects.select_for_update() if lock else Coupon.objects.all()
    coupon = queryset.filter(code=code).first() if code else None
    if coupon is None or not coupon.is_active:
        # Same message for unknown and disabled codes so codes cannot be probed.
        cache.set(failure_key, cache.get(failure_key, 0) + 1, COUPON_FAILURE_WINDOW)
        raise CouponError("کد تخفیف معتبر نیست.")
    if not coupon.is_within_dates():
        raise CouponError("مهلت استفاده از این کد تخفیف تمام شده یا هنوز شروع نشده است.")
    if subtotal < coupon.min_order_total:
        raise CouponError(f"حداقل مبلغ سفارش برای این کد {fa_price(coupon.min_order_total)} تومان است.")
    if coupon.usage_limit is not None and coupon_use_count(coupon) >= coupon.usage_limit:
        raise CouponError("ظرفیت استفاده از این کد تخفیف تمام شده است.")
    if coupon.per_user_limit is not None and coupon_use_count(coupon, user) >= coupon.per_user_limit:
        raise CouponError("شما قبلاً از این کد تخفیف استفاده کرده‌اید.")
    discount = coupon.calculate_discount(subtotal)
    if discount <= 0:
        raise CouponError("این کد برای مبلغ این سفارش تخفیفی ایجاد نمی‌کند.")
    return coupon, discount


def release_stale_orders():
    cutoff = timezone.now() - PENDING_PAYMENT_TTL
    return Order.objects.filter(
        status=Order.Status.PENDING_PAYMENT,
        created_at__lt=cutoff,
    ).update(status=Order.Status.EXPIRED, updated_at=timezone.now())


def cart_listing_problems(user, listing_ids):
    """Return the set of listing ids that cannot be ordered right now."""
    orderable = set(
        Listing.objects.public().filter(pk__in=listing_ids).exclude(seller=user).values_list("pk", flat=True)
    )
    reserved = set(
        OrderItem.objects.filter(
            listing_id__in=listing_ids,
            order__status__in=ACTIVE_ORDER_STATUSES,
        ).values_list("listing_id", flat=True)
    )
    return {listing_id for listing_id in listing_ids if listing_id not in orderable or listing_id in reserved}


def add_to_cart(user, listing):
    """Return (cart_item, created) or raise CheckoutError with a Persian message."""
    if listing.seller_id == user.pk:
        raise CheckoutError("نمی‌توانید آگهی خودتان را به سبد خرید اضافه کنید.")
    release_stale_orders()
    if cart_listing_problems(user, [listing.pk]):
        raise CheckoutError("این آگهی در حال حاضر قابل خرید نیست.")
    return CartItem.objects.get_or_create(user=user, listing=listing)


def checkout(user, shipping):
    """Create a pending order from the user's cart. `shipping` is a cleaned dict."""
    release_stale_orders()
    cart_items = list(CartItem.objects.filter(user=user).select_related("listing__brand"))
    if not cart_items:
        raise CheckoutError("سبد خرید شما خالی است.")

    listing_ids = [item.listing_id for item in cart_items]
    with transaction.atomic():
        # Lock the listing rows so two buyers cannot reserve the same phone at once.
        list(Listing.objects.select_for_update().filter(pk__in=listing_ids).order_by("pk").values_list("pk", flat=True))

        problems = cart_listing_problems(user, listing_ids)
        if problems:
            names = [
                f"{item.listing.brand.name} {item.listing.model_name}"
                for item in cart_items
                if item.listing_id in problems
            ]
            raise CheckoutError("برخی آگهی‌ها دیگر در دسترس نیستند: " + "، ".join(names))

        subtotal = sum(item.listing.price for item in cart_items)
        coupon, discount = None, 0
        coupon_code = (shipping.get("coupon_code") or "").strip()
        if coupon_code:
            # Locks the coupon row, so two simultaneous checkouts cannot exceed its usage limit.
            coupon, discount = apply_coupon(user, coupon_code, subtotal, lock=True)
        order = Order.objects.create(
            buyer=user,
            total=subtotal - discount,
            discount_amount=discount,
            coupon=coupon,
            coupon_code=coupon.code if coupon else "",
            recipient_name=shipping["recipient_name"],
            phone=shipping["phone"],
            city=shipping["city"],
            address=shipping["address"],
        )
        OrderItem.objects.bulk_create(
            [
                OrderItem(
                    order=order,
                    listing=item.listing,
                    seller_id=item.listing.seller_id,
                    title=f"{item.listing.brand.name} {item.listing.model_name}",
                    price=item.listing.price,
                )
                for item in cart_items
            ]
        )
        CartItem.objects.filter(user=user, listing_id__in=listing_ids).delete()
    return order


def start_payment(order):
    """Create a Payment at the gateway and return the URL the browser should be sent to."""
    gateway = get_gateway()
    result = gateway.request_payment(
        amount_toman=order.total,
        description=f"سفارش {order.number} - BENQ",
        callback_url=callback_url(),
        order_number=order.number,
    )
    Payment.objects.create(
        order=order,
        gateway=gateway.name,
        authority=result.authority,
        amount=order.total,
    )
    return result.redirect_url


def retry_payment(order):
    release_stale_orders()
    order.refresh_from_db()
    if not order.is_payable:
        raise CheckoutError("مهلت پرداخت این سفارش تمام شده است. لطفاً سفارش جدیدی ثبت کنید.")
    return start_payment(order)


def _listings_still_available(order):
    listing_ids = list(order.items.values_list("listing_id", flat=True))
    if not listing_ids or None in listing_ids:
        return False
    public_ids = set(Listing.objects.public().filter(pk__in=listing_ids).values_list("pk", flat=True))
    if public_ids != set(listing_ids):
        return False
    taken_elsewhere = (
        OrderItem.objects.filter(listing_id__in=listing_ids, order__status=Order.Status.PAID)
        .exclude(order=order)
        .exists()
    )
    return not taken_elsewhere


def _mark_listings_sold(order):
    listing_ids = list(order.items.values_list("listing_id", flat=True))
    Listing.objects.filter(pk__in=listing_ids).update(
        status=Listing.Status.SOLD,
        is_featured=False,
        updated_at=timezone.now(),
    )


def complete_payment(*, authority, status_ok, buyer):
    """Verify a gateway callback and finalize the order. Safe to call more than once."""
    payment = Payment.objects.select_related("order").filter(authority=authority, order__buyer=buyer).first()
    if payment is None:
        raise Payment.DoesNotExist()
    if payment.status == Payment.Status.SUCCEEDED:
        return payment.order

    verification = GatewayVerification(success=False)
    if status_ok:
        gateway = get_gateway()
        if gateway.name != payment.gateway:
            raise PaymentError("درگاه پرداخت این تراکنش با تنظیمات فعلی سازگار نیست.")
        # Verify with the gateway using the stored amount, never the amount from the request.
        verification = gateway.verify(authority=authority, amount_toman=payment.amount)

    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment.pk)
        order = Order.objects.select_for_update().get(pk=payment.order_id)
        if payment.status == Payment.Status.SUCCEEDED:
            return order
        if not verification.success:
            if payment.status == Payment.Status.PENDING:
                payment.status = Payment.Status.FAILED
                payment.save(update_fields=["status", "updated_at"])
            return order

        payment.status = Payment.Status.SUCCEEDED
        payment.ref_id = verification.ref_id
        payment.save(update_fields=["status", "ref_id", "updated_at"])

        if order.status in (Order.Status.PENDING_PAYMENT, Order.Status.EXPIRED):
            if _listings_still_available(order):
                _mark_listings_sold(order)
                order.status = Order.Status.PAID
                order.paid_at = timezone.now()
            else:
                # Money was captured but the item was taken meanwhile: admin must refund.
                order.status = Order.Status.CONFLICT
            order.save(update_fields=["status", "paid_at", "updated_at"])
        elif order.status == Order.Status.CANCELED:
            # The buyer paid an order staff had already canceled: money must be refunded manually.
            order.status = Order.Status.CONFLICT
            order.save(update_fields=["status", "updated_at"])
    return order


def reverify_payment(payment):
    """Ask the gateway again about a payment that never completed (staff action)."""
    if payment.status == Payment.Status.SUCCEEDED:
        raise OrderActionError("این پرداخت قبلاً تأیید شده است.")
    return complete_payment(authority=payment.authority, status_ok=True, buyer=payment.order.buyer)


def cancel_order(order):
    """Cancel an unpaid order; its listings are released immediately."""
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status != Order.Status.PENDING_PAYMENT:
            raise OrderActionError("فقط سفارش در انتظار پرداخت قابل لغو است.")
        order.status = Order.Status.CANCELED
        order.save(update_fields=["status", "updated_at"])
    return order


def refund_order(order, *, relist=False):
    """Record that a paid (or conflicting) order was refunded at the gateway.

    The money itself is returned through the gateway panel; this only updates BENQ's records.
    With `relist`, listings that were marked sold by this order become published again.
    """
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status not in (Order.Status.PAID, Order.Status.CONFLICT):
            raise OrderActionError("فقط سفارش پرداخت‌شده یا نیازمند بررسی را می‌توان بازپرداخت ثبت کرد.")
        was_paid = order.status == Order.Status.PAID
        order.status = Order.Status.REFUNDED
        order.save(update_fields=["status", "updated_at"])
        if relist and was_paid:
            listing_ids = [pk for pk in order.items.values_list("listing_id", flat=True) if pk]
            still_sold_elsewhere = set(
                OrderItem.objects.filter(listing_id__in=listing_ids, order__status=Order.Status.PAID)
                .exclude(order=order)
                .values_list("listing_id", flat=True)
            )
            Listing.objects.filter(pk__in=set(listing_ids) - still_sold_elsewhere, status=Listing.Status.SOLD).update(
                status=Listing.Status.PUBLISHED,
                updated_at=timezone.now(),
            )
    return order


def update_shipping(order, *, status, tracking_code="", note="", actor=None):
    """Move a paid order through the shipping workflow and keep a history entry."""
    valid = {value for value, _label in Order.ShippingStatus.choices}
    if status not in valid:
        raise OrderActionError("وضعیت ارسال معتبر نیست.")
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status != Order.Status.PAID:
            raise OrderActionError("وضعیت ارسال فقط برای سفارش پرداخت‌شده قابل تغییر است.")
        changed = status != order.shipping_status or tracking_code != order.tracking_code
        if not changed and not note:
            raise OrderActionError("تغییری برای ثبت وجود ندارد.")
        now = timezone.now()
        order.shipping_status = status
        order.tracking_code = tracking_code
        if status in (Order.ShippingStatus.SHIPPED, Order.ShippingStatus.DELIVERED) and order.shipped_at is None:
            order.shipped_at = now
        if status == Order.ShippingStatus.DELIVERED:
            order.delivered_at = now
        elif order.delivered_at is not None:
            order.delivered_at = None
        order.save(update_fields=["shipping_status", "tracking_code", "shipped_at", "delivered_at", "updated_at"])
        ShippingEvent.objects.create(
            order=order, status=status, tracking_code=tracking_code, note=note, created_by=actor
        )
    return order
