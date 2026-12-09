from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.orders.models import Order
from apps.orders.services import OrderActionError, cancel_order, refund_order, update_shipping
from apps.panel.audit import log_action
from apps.panel.forms import OrderFilterForm, OrderNoteForm, ShippingUpdateForm
from apps.panel.permissions import staff_required
from apps.panel.rbac import REFUND_ORDERS, user_has_capability
from apps.panel.views.common import filter_form, paginate


@staff_required
def order_list(request):
    form, cleaned = filter_form(OrderFilterForm, request)
    queryset = Order.objects.select_related("buyer").annotate(item_count=Count("items"))
    query = cleaned.get("q", "")
    if query:
        queryset = queryset.filter(
            Q(number__icontains=query)
            | Q(buyer__phone__icontains=query)
            | Q(phone__icontains=query)
            | Q(recipient_name__icontains=query)
        )
    if cleaned.get("status"):
        queryset = queryset.filter(status=cleaned["status"])
    if cleaned.get("shipping"):
        queryset = queryset.filter(status=Order.Status.PAID, shipping_status=cleaned["shipping"])
    page = paginate(request, queryset.order_by("-created_at", "-id"))
    return render(request, "panel/orders_list.html", {"form": form, "page": page})


def _order_or_404(number):
    return get_object_or_404(
        Order.objects.select_related("buyer", "coupon").prefetch_related(
            "items__listing", "items__seller", "payments", "shipping_events__created_by"
        ),
        number=number,
    )


@staff_required
def order_detail(request, number):
    order = _order_or_404(number)
    return render(
        request,
        "panel/order_detail.html",
        {
            "order": order,
            "shipping_form": ShippingUpdateForm(
                initial={"shipping_status": order.shipping_status, "tracking_code": order.tracking_code}
            ),
            "note_form": OrderNoteForm(initial={"admin_note": order.admin_note}),
            "can_refund_orders": user_has_capability(request.user, REFUND_ORDERS),
        },
    )


@staff_required
@require_POST
def order_action(request, number):
    order = _order_or_404(number)
    action = request.POST.get("action", "")

    if action == "shipping":
        form = ShippingUpdateForm(request.POST)
        if not form.is_valid():
            errors = " ".join(error for errors in form.errors.values() for error in errors)
            messages.error(request, errors or "اطلاعات ارسال معتبر نیست.")
        else:
            data = form.cleaned_data
            try:
                update_shipping(
                    order,
                    status=data["shipping_status"],
                    tracking_code=data["tracking_code"],
                    note=data["note"],
                    actor=request.user,
                )
            except OrderActionError as exc:
                messages.error(request, str(exc))
            else:
                log_action(
                    request, "order.shipping", order, f"{order.number}: {data['shipping_status']} {data['tracking_code']}"
                )
                messages.success(request, "وضعیت ارسال ثبت شد.")
    elif action == "note":
        form = OrderNoteForm(request.POST)
        if form.is_valid():
            order.admin_note = form.cleaned_data["admin_note"]
            order.save(update_fields=["admin_note", "updated_at"])
            log_action(request, "order.note", order, order.number)
            messages.success(request, "یادداشت ذخیره شد.")
        else:
            messages.error(request, "یادداشت معتبر نیست (حداکثر ۱۰۰۰ نویسه).")
    elif action == "cancel":
        try:
            cancel_order(order)
        except OrderActionError as exc:
            messages.error(request, str(exc))
        else:
            log_action(request, "order.cancel", order, order.number)
            messages.success(request, "سفارش لغو شد و آگهی‌ها آزاد شدند.")
    elif action == "refund":
        if not user_has_capability(request.user, REFUND_ORDERS):
            raise PermissionDenied("اجازه ثبت بازپرداخت را ندارید.")
        try:
            refund_order(order, relist=request.POST.get("relist") == "1")
        except OrderActionError as exc:
            messages.error(request, str(exc))
        else:
            log_action(request, "order.refund", order, order.number)
            messages.success(
                request,
                "بازپرداخت در سامانه ثبت شد. توجه: بازگشت وجه باید از پنل درگاه پرداخت انجام شود.",
            )
    else:
        messages.error(request, "عملیات نامعتبر است.")
    return redirect("panel:order_detail", number=order.number)
