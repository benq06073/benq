from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.orders.models import Coupon, Order
from apps.orders.services import ACTIVE_ORDER_STATUSES
from apps.panel.audit import log_action
from apps.panel.forms import CouponFilterForm, CouponForm
from apps.panel.permissions import staff_required
from apps.panel.views.common import filter_form, paginate


@staff_required
def coupon_list(request):
    form, cleaned = filter_form(CouponFilterForm, request)
    queryset = Coupon.objects.annotate(
        used=Count("orders", filter=Q(orders__status__in=ACTIVE_ORDER_STATUSES)),
        given=Sum("orders__discount_amount", filter=Q(orders__status=Order.Status.PAID)),
    )
    query = cleaned.get("q", "")
    if query:
        queryset = queryset.filter(Q(code__icontains=query.upper()) | Q(title__icontains=query))
    if cleaned.get("state") == "active":
        queryset = queryset.filter(is_active=True)
    elif cleaned.get("state") == "inactive":
        queryset = queryset.filter(is_active=False)
    page = paginate(request, queryset.order_by("-created_at", "-id"))
    return render(request, "panel/coupons_list.html", {"form": form, "page": page})


@staff_required
def coupon_create(request):
    form = CouponForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        coupon = form.save(commit=False)
        coupon.created_by = request.user
        coupon.save()
        log_action(request, "coupon.create", coupon, coupon.code)
        messages.success(request, "کد تخفیف ساخته شد.")
        return redirect("panel:coupons")
    return render(request, "panel/form_page.html", {"form": form, "title": "کد تخفیف جدید", "back": "panel:coupons"})


@staff_required
def coupon_edit(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    form = CouponForm(request.POST or None, instance=coupon)
    if request.method == "POST" and form.is_valid():
        form.save()
        log_action(request, "coupon.update", coupon, coupon.code)
        messages.success(request, "تغییرها ذخیره شد.")
        return redirect("panel:coupons")
    return render(
        request, "panel/form_page.html", {"form": form, "title": f"ویرایش کد {coupon.code}", "back": "panel:coupons"}
    )


@staff_required
@require_POST
def coupon_toggle(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    coupon.is_active = not coupon.is_active
    coupon.save(update_fields=["is_active", "updated_at"])
    log_action(request, "coupon.enable" if coupon.is_active else "coupon.disable", coupon, coupon.code)
    messages.success(request, "کد فعال شد." if coupon.is_active else "کد غیرفعال شد.")
    return redirect("panel:coupons")


@staff_required
@require_POST
def coupon_delete(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    if coupon.orders.exists():
        messages.error(request, "این کد در سفارش‌ها استفاده شده و حذف نمی‌شود؛ آن را غیرفعال کنید.")
        return redirect("panel:coupons")
    code = coupon.code
    log_action(request, "coupon.delete", coupon, code)
    coupon.delete()
    messages.success(request, f"کد {code} حذف شد.")
    return redirect("panel:coupons")
