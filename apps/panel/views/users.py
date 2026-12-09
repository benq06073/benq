from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.catalog.models import Listing
from apps.orders.models import Order, SellerReview
from apps.panel.audit import log_action
from apps.panel.forms import UserFilterForm, UserRoleForm
from apps.panel.permissions import staff_required
from apps.panel.rbac import MANAGE_USERS, user_has_capability
from apps.panel.views.common import filter_form, paginate, redirect_back
from apps.shops.models import Shop


@staff_required
def user_list(request):
    form, cleaned = filter_form(UserFilterForm, request)
    queryset = User.objects.annotate(
        order_count=Count("orders", distinct=True), listing_count=Count("listings", distinct=True)
    )
    query = cleaned.get("q", "")
    if query:
        queryset = queryset.filter(
            Q(phone__icontains=query) | Q(first_name__icontains=query) | Q(last_name__icontains=query) | Q(city__icontains=query)
        )
    if cleaned.get("role"):
        queryset = queryset.filter(role=cleaned["role"])
    state = cleaned.get("state")
    if state == "active":
        queryset = queryset.filter(is_active=True)
    elif state == "inactive":
        queryset = queryset.filter(is_active=False)
    elif state == "staff":
        queryset = queryset.filter(is_staff=True)
    page = paginate(request, queryset.order_by("-date_joined", "-id"))
    return render(request, "panel/users_list.html", {"form": form, "page": page})


@staff_required
def user_detail(request, pk):
    target = get_object_or_404(User, pk=pk)
    orders = Order.objects.filter(buyer=target).order_by("-created_at")[:5]
    listings = Listing.objects.filter(seller=target).select_related("brand").order_by("-created_at")[:5]
    return render(
        request,
        "panel/user_detail.html",
        {
            "target": target,
            "shop": target.owned_shop(),
            "orders": orders,
            "listings": listings,
            "order_count": Order.objects.filter(buyer=target).count(),
            "listing_count": Listing.objects.filter(seller=target).count(),
            "reviews_given": SellerReview.objects.filter(buyer=target).count(),
            "reviews_received": SellerReview.objects.filter(seller=target).count(),
            "role_form": UserRoleForm(initial={"role": target.role}),
            "can_edit": _edit_block(request.user, target) is None
            and user_has_capability(request.user, MANAGE_USERS),
            "can_edit_staff": request.user.is_superuser and not target.is_superuser and target.pk != request.user.pk,
        },
    )


def _edit_block(actor, target):
    """Return a Persian reason when `actor` may not change `target`, otherwise None."""
    if target.pk == actor.pk:
        return "نمی‌توانید حساب خودتان را از اینجا تغییر دهید."
    if target.is_superuser:
        return "حساب مدیر ارشد از پنل قابل تغییر نیست."
    if target.is_staff and not actor.is_superuser:
        return "فقط مدیر ارشد می‌تواند حساب مدیران را تغییر دهد."
    return None


@staff_required
@require_POST
def user_action(request, pk):
    target = get_object_or_404(User, pk=pk)
    action = request.POST.get("action", "")
    reason = _edit_block(request.user, target)
    if reason:
        messages.error(request, reason)
        return redirect("panel:user_detail", pk=pk)

    if action == "toggle_staff":
        if not request.user.is_superuser:
            raise PermissionDenied("فقط مدیر ارشد می‌تواند دسترسی مدیریت بدهد یا بگیرد.")
        target.is_staff = not target.is_staff
        target.save(update_fields=["is_staff"])
        log_action(request, "user.staff_on" if target.is_staff else "user.staff_off", target, target.phone)
        messages.success(request, "دسترسی مدیریت داده شد." if target.is_staff else "دسترسی مدیریت برداشته شد.")
        return redirect("panel:user_detail", pk=pk)

    if action in ("toggle_active", "set_role") and not user_has_capability(request.user, MANAGE_USERS):
        raise PermissionDenied("اجازه مدیریت کاربران را ندارید.")

    if action == "toggle_active":
        target.is_active = not target.is_active
        target.save(update_fields=["is_active"])
        log_action(request, "user.activate" if target.is_active else "user.deactivate", target, target.phone)
        messages.success(request, "حساب فعال شد." if target.is_active else "حساب غیرفعال شد (آگهی‌های او از سایت پنهان می‌شود).")
    elif action == "set_role":
        form = UserRoleForm(request.POST)
        if form.is_valid():
            old = target.role
            target.role = form.cleaned_data["role"]
            target.save(update_fields=["role"])
            log_action(request, "user.role", target, f"{target.phone}: {old} ← {target.role}")
            messages.success(request, "نقش کاربر تغییر کرد.")
        else:
            messages.error(request, "نقش معتبر نیست.")
    else:
        messages.error(request, "عملیات نامعتبر است.")
    return redirect("panel:user_detail", pk=pk)


@staff_required
def shop_list(request):
    status = request.GET.get("status", "")
    queryset = Shop.objects.select_related("owner").annotate(listing_count=Count("listings"))
    if status in {value for value, _label in Shop.Status.choices}:
        queryset = queryset.filter(status=status)
    query = request.GET.get("q", "").strip()[:80]
    if query:
        queryset = queryset.filter(Q(name__icontains=query) | Q(owner__phone__icontains=query) | Q(city__icontains=query))
    counts = dict(Shop.objects.values("status").annotate(total=Count("id")).values_list("status", "total"))
    tabs = [
        {"value": value, "label": label, "count": counts.get(value, 0)} for value, label in Shop.Status.choices
    ]
    page = paginate(request, queryset.order_by("name"))
    return render(
        request, "panel/shops_list.html", {"page": page, "tabs": tabs, "active_status": status, "query": query}
    )


@staff_required
@require_POST
def shop_status(request, pk):
    shop = get_object_or_404(Shop, pk=pk)
    new_status = request.POST.get("status", "")
    if new_status not in {value for value, _label in Shop.Status.choices}:
        messages.error(request, "وضعیت معتبر نیست.")
    else:
        old = shop.status
        shop.status = new_status
        shop.save(update_fields=["status", "updated_at"])
        log_action(request, "shop.status", shop, f"{shop.name}: {old} ← {new_status}")
        messages.success(request, "وضعیت فروشگاه تغییر کرد.")
    return redirect_back(request, "panel:shops")
