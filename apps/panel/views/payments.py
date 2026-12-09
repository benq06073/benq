from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.orders.models import Order, Payment
from apps.orders.payments import PaymentError
from apps.orders.services import OrderActionError, reverify_payment
from apps.panel.audit import log_action
from apps.panel.forms import PaymentFilterForm
from apps.panel.permissions import capability_required, staff_required
from apps.panel.rbac import REVERIFY_PAYMENTS, user_has_capability
from apps.panel.views.common import filter_form, paginate


@staff_required
def payment_list(request):
    form, cleaned = filter_form(PaymentFilterForm, request)
    queryset = Payment.objects.select_related("order", "order__buyer")
    query = cleaned.get("q", "")
    if query:
        queryset = queryset.filter(
            Q(authority__icontains=query) | Q(ref_id__icontains=query) | Q(order__number__icontains=query)
        )
    if cleaned.get("status"):
        queryset = queryset.filter(status=cleaned["status"])
    totals = {
        row["status"]: row
        for row in Payment.objects.values("status").annotate(count=Count("id"), amount=Sum("amount"))
    }
    summary = [
        {"label": label, "count": totals.get(value, {}).get("count", 0), "amount": totals.get(value, {}).get("amount") or 0}
        for value, label in Payment.Status.choices
    ]
    page = paginate(request, queryset.order_by("-created_at", "-id"))
    return render(request, "panel/payments_list.html", {"form": form, "page": page, "summary": summary})


@staff_required
def payment_detail(request, pk):
    payment = get_object_or_404(Payment.objects.select_related("order", "order__buyer"), pk=pk)
    needs_refund = payment.status == Payment.Status.SUCCEEDED and payment.order.status in (
        Order.Status.CONFLICT,
        Order.Status.CANCELED,
    )
    can_reverify = payment.status != Payment.Status.SUCCEEDED and user_has_capability(
        request.user, REVERIFY_PAYMENTS
    )
    return render(
        request,
        "panel/payment_detail.html",
        {
            "payment": payment,
            "needs_refund": needs_refund,
            "can_reverify": can_reverify,
        },
    )


@capability_required(REVERIFY_PAYMENTS)
@require_POST
def payment_verify(request, pk):
    payment = get_object_or_404(Payment.objects.select_related("order__buyer"), pk=pk)
    try:
        order = reverify_payment(payment)
    except (OrderActionError, PaymentError) as exc:
        messages.error(request, str(exc))
    else:
        payment.refresh_from_db()
        log_action(request, "payment.reverify", payment, f"{payment.authority} → {payment.status}؛ سفارش {order.status}")
        messages.success(request, f"استعلام انجام شد: وضعیت پرداخت «{payment.get_status_display()}» است.")
    return redirect("panel:payment_detail", pk=pk)
