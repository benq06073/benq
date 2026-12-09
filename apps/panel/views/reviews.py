from django.contrib import messages
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.orders.models import SellerReview
from apps.panel.audit import log_action
from apps.panel.forms import ReviewFilterForm
from apps.panel.permissions import staff_required
from apps.panel.views.common import filter_form, paginate, redirect_back


@staff_required
def review_list(request):
    form, cleaned = filter_form(ReviewFilterForm, request)
    queryset = SellerReview.objects.select_related("order", "seller", "buyer")
    query = cleaned.get("q", "")
    if query:
        queryset = queryset.filter(
            Q(comment__icontains=query)
            | Q(order__number__icontains=query)
            | Q(seller__phone__icontains=query)
            | Q(buyer__phone__icontains=query)
        )
    if cleaned.get("rating"):
        queryset = queryset.filter(rating=int(cleaned["rating"]))
    if cleaned.get("visibility") == "visible":
        queryset = queryset.filter(is_visible=True)
    elif cleaned.get("visibility") == "hidden":
        queryset = queryset.filter(is_visible=False)
    overall = SellerReview.objects.aggregate(total=Count("id"), avg=Avg("rating"), hidden=Count("id", filter=Q(is_visible=False)))
    page = paginate(request, queryset.order_by("-created_at", "-id"))
    return render(request, "panel/reviews_list.html", {"form": form, "page": page, "overall": overall})


@staff_required
@require_POST
def review_action(request, pk):
    review = get_object_or_404(SellerReview, pk=pk)
    action = request.POST.get("action", "")
    if action in ("hide", "show"):
        review.is_visible = action == "show"
        review.moderated_at = timezone.now()
        review.save(update_fields=["is_visible", "moderated_at"])
        log_action(request, f"review.{action}", review, f"سفارش {review.order.number}")
        messages.success(request, "نظر دوباره نمایش داده می‌شود." if review.is_visible else "نظر از سایت پنهان شد.")
    elif action == "delete":
        log_action(request, "review.delete", review, f"سفارش {review.order.number}؛ امتیاز {review.rating}")
        review.delete()
        messages.success(request, "نظر حذف شد (خریدار می‌تواند دوباره امتیاز ثبت کند).")
    else:
        messages.error(request, "عملیات نامعتبر است.")
    return redirect_back(request, "panel:reviews")
