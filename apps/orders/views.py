from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from apps.catalog.models import Listing
from apps.orders.forms import ReviewForm, ShippingForm
from apps.orders.models import CartItem, Order, OrderItem, Payment, SellerReview
from apps.orders.payments import PaymentError, SandboxGateway
from apps.orders.reviews import order_seller_rows
from apps.core.templatetags.benq import fa_price
from apps.orders.services import (
    CheckoutError,
    CouponError,
    add_to_cart,
    apply_coupon,
    cart_listing_problems,
    checkout,
    complete_payment,
    release_stale_orders,
    retry_payment,
    start_payment,
)


def _cart_rows(user):
    items = list(CartItem.objects.filter(user=user).select_related("listing__brand").order_by("created_at", "id"))
    problems = cart_listing_problems(user, [item.listing_id for item in items])
    rows = [{"item": item, "unavailable": item.listing_id in problems} for item in items]
    payable_total = sum(item.listing.price for item in items if item.listing_id not in problems)
    return rows, problems, payable_total


CART_COUPON_SESSION_KEY = "cart_coupon_code"


@login_required
def cart_view(request):
    release_stale_orders()
    rows, problems, payable_total = _cart_rows(request.user)
    coupon_code = ""
    discount_amount = 0
    coupon_notice = ""
    saved_code = request.session.get(CART_COUPON_SESSION_KEY, "")
    if saved_code and payable_total:
        try:
            coupon, discount_amount = apply_coupon(request.user, saved_code, payable_total)
        except CouponError:
            # The saved code stopped being valid (expired, exhausted, or the cart
            # shrank below its minimum): drop it instead of surprising the buyer later.
            request.session.pop(CART_COUPON_SESSION_KEY, None)
            coupon_notice = "کد تخفیف ذخیره‌شده دیگر معتبر نیست و از سبد حذف شد."
        else:
            coupon_code = coupon.code
    return render(
        request,
        "orders/cart.html",
        {
            "rows": rows,
            "has_unavailable": bool(problems),
            "payable_count": len(rows) - len(problems),
            "payable_total": payable_total,
            "coupon_code": coupon_code,
            "discount_amount": discount_amount,
            "final_total": payable_total - discount_amount,
            "coupon_notice": coupon_notice,
        },
    )


@login_required
@require_POST
def cart_coupon_apply(request):
    _rows, _problems, payable_total = _cart_rows(request.user)
    if not payable_total:
        messages.error(request, "سبد خرید شما خالی است یا آگهی قابل خریدی در آن نیست.")
        return redirect("orders:cart")
    try:
        coupon, discount = apply_coupon(request.user, request.POST.get("coupon_code", ""), payable_total)
    except CouponError as exc:
        messages.error(request, str(exc))
    else:
        request.session[CART_COUPON_SESSION_KEY] = coupon.code
        messages.success(request, f"کد تخفیف اعمال شد؛ {fa_price(discount)} تومان از مبلغ سبد کم می‌شود.")
    return redirect("orders:cart")


@login_required
@require_POST
def cart_coupon_remove(request):
    request.session.pop(CART_COUPON_SESSION_KEY, None)
    messages.success(request, "کد تخفیف از سبد حذف شد.")
    return redirect("orders:cart")


@login_required
@require_POST
def cart_add(request, slug):
    listing = get_object_or_404(Listing.objects.public(), slug=slug)
    try:
        _item, created = add_to_cart(request.user, listing)
    except CheckoutError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "آگهی به سبد خرید اضافه شد." if created else "این آگهی از قبل در سبد شماست.")
    return redirect("orders:cart")


@login_required
@require_POST
def cart_remove(request, item_id):
    CartItem.objects.filter(user=request.user, pk=item_id).delete()
    messages.success(request, "آگهی از سبد خرید حذف شد.")
    return redirect("orders:cart")


def _rows_with_discount(request, rows, subtotal):
    """Attach a display-only `final_price` to each row when the cart coupon applies.

    The coupon discount belongs to the whole cart, so for display it is split
    across rows proportionally to price (rounding remainder goes to the
    priciest row, keeping the row finals summed to the payable amount). The
    checkout service re-validates the exact discount again at order time.
    """
    for row in rows:
        row["final_price"] = None
        row["discount_percent"] = None
    code = request.session.get(CART_COUPON_SESSION_KEY, "")
    if not code or not subtotal:
        return rows
    try:
        _coupon, discount = apply_coupon(request.user, code, subtotal)
    except CouponError:
        return rows
    if not discount:
        return rows
    shares = [discount * row["item"].listing.price // subtotal for row in rows]
    remainder = discount - sum(shares)
    if remainder:
        priciest = max(range(len(rows)), key=lambda i: rows[i]["item"].listing.price)
        shares[priciest] += remainder
    for row, share in zip(rows, shares):
        price = row["item"].listing.price
        row["final_price"] = price - share
        if share:
            percent = (int(share) * 200 + int(price)) // (2 * int(price))
            row["discount_percent"] = percent or None
    return rows


@login_required
def checkout_view(request):
    release_stale_orders()
    rows, problems, payable_total = _cart_rows(request.user)
    if not rows:
        messages.info(request, "سبد خرید شما خالی است.")
        return redirect("orders:cart")
    if problems:
        messages.error(request, "برخی آگهی‌های سبد دیگر در دسترس نیستند. لطفاً آن‌ها را حذف کنید.")
        return redirect("orders:cart")
    rows = _rows_with_discount(request, rows, payable_total)

    if request.method == "POST":
        form = ShippingForm(request.POST)
        if form.is_valid():
            # Coupons are entered on the cart page only; checkout just uses the
            # code saved there (re-validated with a lock inside the service).
            shipping = {
                **form.cleaned_data,
                "coupon_code": request.session.get(CART_COUPON_SESSION_KEY, ""),
            }
            try:
                order = checkout(request.user, shipping)
                request.session.pop(CART_COUPON_SESSION_KEY, None)
            except CouponError as exc:
                request.session.pop(CART_COUPON_SESSION_KEY, None)
                form.add_error(None, str(exc))
                rows = _rows_with_discount(request, rows, payable_total)
                return render(request, "orders/checkout.html", {"form": form, "rows": rows})
            except CheckoutError as exc:
                messages.error(request, str(exc))
                return redirect("orders:cart")
            try:
                gateway_url = start_payment(order)
            except PaymentError as exc:
                messages.error(request, str(exc))
                return redirect(order.get_absolute_url())
            return HttpResponseRedirect(gateway_url)
    else:
        form = ShippingForm(initial={"phone": request.user.phone})

    return render(request, "orders/checkout.html", {"form": form, "rows": rows})


@login_required
def order_list(request):
    orders = Order.objects.filter(buyer=request.user).annotate(item_count=Count("items"))
    return render(request, "orders/list.html", {"orders": orders})


@login_required
def order_detail(request, number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items__seller", "payments", "reviews", "shipping_events"),
        number=number,
        buyer=request.user,
    )
    seller_rows = order_seller_rows(order) if order.status == Order.Status.PAID else []
    return render(request, "orders/detail.html", {"order": order, "seller_rows": seller_rows})


@login_required
@require_POST
def review_create(request, number, seller_id):
    order = get_object_or_404(
        Order.objects.prefetch_related("items__seller"),
        number=number,
        buyer=request.user,
        status=Order.Status.PAID,
    )
    seller = next((item.seller for item in order.items.all() if item.seller_id == seller_id), None)
    if seller is None:
        raise Http404()

    form = ReviewForm(request.POST)
    if not form.is_valid():
        errors = " ".join(error for messages_list in form.errors.values() for error in messages_list)
        messages.error(request, errors or "امتیاز معتبر نیست.")
        return redirect(order.get_absolute_url())

    try:
        with transaction.atomic():
            SellerReview.objects.create(
                order=order,
                seller=seller,
                buyer=request.user,
                rating=form.cleaned_data["rating"],
                comment=form.cleaned_data["comment"],
            )
    except IntegrityError:
        messages.error(request, "برای این فروشنده قبلاً امتیاز ثبت کرده‌اید.")
    else:
        messages.success(request, "امتیاز شما ثبت شد. سپاسگزاریم.")
    return redirect(order.get_absolute_url())


@login_required
@require_POST
def order_pay(request, number):
    order = get_object_or_404(Order, number=number, buyer=request.user)
    try:
        gateway_url = retry_payment(order)
    except (CheckoutError, PaymentError) as exc:
        messages.error(request, str(exc))
        return redirect(order.get_absolute_url())
    return HttpResponseRedirect(gateway_url)


@login_required
@require_GET
def payment_callback(request):
    authority = request.GET.get("Authority", "")
    if not authority:
        raise Http404()
    try:
        order = complete_payment(
            authority=authority,
            status_ok=request.GET.get("Status") == "OK",
            buyer=request.user,
        )
    except Payment.DoesNotExist:
        raise Http404()
    except PaymentError as exc:
        messages.error(request, str(exc))
        return redirect("orders:list")

    if order.status == Order.Status.PAID:
        messages.success(request, f"پرداخت با موفقیت انجام شد. شماره سفارش: {order.number}")
    elif order.status == Order.Status.CONFLICT:
        messages.error(
            request,
            "پرداخت دریافت شد، اما آگهی پیش از پرداخت شما فروخته شده است. "
            "مبلغ توسط پشتیبانی بازگردانده می‌شود؛ لطفاً با پشتیبانی تماس بگیرید.",
        )
    else:
        messages.error(request, "پرداخت انجام نشد. می‌توانید تا پایان مهلت دوباره پرداخت کنید.")
    return redirect(order.get_absolute_url())


@login_required
def sandbox_pay(request, authority):
    # Development-only payment page. Never reachable when a real gateway is configured.
    if settings.PAYMENT_GATEWAY != "sandbox":
        raise Http404()
    payment = get_object_or_404(
        Payment.objects.select_related("order"),
        authority=authority,
        order__buyer=request.user,
        gateway="sandbox",
    )
    if request.method == "POST":
        success = request.POST.get("action") == "ok"
        SandboxGateway().record_outcome(authority, success=success)
        query = urlencode({"Authority": authority, "Status": "OK" if success else "NOK"})
        return redirect(f"{reverse('orders:payment_callback')}?{query}")
    return render(request, "orders/sandbox_pay.html", {"payment": payment})


@login_required
def sales(request):
    items = (
        OrderItem.objects.filter(seller=request.user, order__status=Order.Status.PAID)
        .select_related("order")
        .order_by("-order__paid_at", "-id")
    )
    totals = items.aggregate(total=Sum("price"), count=Count("id"))
    return render(request, "orders/sales.html", {"items": items, "totals": totals})
