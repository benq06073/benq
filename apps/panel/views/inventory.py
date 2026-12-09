from decimal import Decimal

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.catalog.models import Listing
from apps.panel.audit import log_action
from apps.panel.forms import INVENTORY_ACTIONS, InventoryBulkForm, InventoryRowForm
from apps.panel.permissions import staff_required
from apps.panel.services import PanelError, change_listing_status, pending_order_listing_ids, stock_state
from apps.panel.views.common import paginate, redirect_back

MIN_PRICE = 100_000
MAX_PRICE = 2_000_000_000
ROUND_TO = 1000

STOCK_FILTERS = [
    ("", "همه"),
    ("available", "موجود"),
    ("reserved", "رزرو"),
    ("sold", "فروخته شده"),
    ("inactive", "غیرفعال"),
]


def _inventory_queryset():
    # Pending/rejected listings are an approval matter (Products); inventory is about stock and price.
    return Listing.objects.select_related("brand", "seller", "shop").filter(
        status__in=[Listing.Status.PUBLISHED, Listing.Status.DRAFT, Listing.Status.SOLD]
    )


@staff_required
def inventory_list(request):
    queryset = _inventory_queryset()
    query = request.GET.get("q", "").strip()[:80]
    if query:
        queryset = queryset.filter(
            Q(model_name__icontains=query) | Q(model_name_en__icontains=query) | Q(seller__phone__icontains=query)
        )
    stock_filter = request.GET.get("stock", "")
    if stock_filter == "sold":
        queryset = queryset.filter(status=Listing.Status.SOLD)
    elif stock_filter == "inactive":
        queryset = queryset.filter(status=Listing.Status.DRAFT)
    elif stock_filter == "reserved":
        queryset = queryset.filter(status=Listing.Status.PUBLISHED, pk__in=pending_order_listing_ids())
    elif stock_filter == "available":
        queryset = queryset.filter(status=Listing.Status.PUBLISHED).exclude(pk__in=pending_order_listing_ids())

    page = paginate(request, queryset.order_by("-updated_at", "-id"), per_page=30)
    reserved = pending_order_listing_ids([listing.pk for listing in page])
    rows = []
    for listing in page:
        code, label = stock_state(listing, reserved)
        rows.append({"listing": listing, "stock_code": code, "stock_label": label})
    return render(
        request,
        "panel/inventory.html",
        {
            "page": page,
            "rows": rows,
            "query": query,
            "stock_filter": stock_filter,
            "stock_filters": STOCK_FILTERS,
            "bulk_actions": INVENTORY_ACTIONS,
        },
    )


@staff_required
@require_POST
def inventory_update(request, pk):
    listing = get_object_or_404(Listing, pk=pk, status__in=[Listing.Status.PUBLISHED, Listing.Status.DRAFT, Listing.Status.SOLD])
    form = InventoryRowForm(request.POST)
    if not form.is_valid():
        messages.error(request, "قیمت یا وضعیت معتبر نیست (حداقل قیمت ۱۰۰ هزار تومان).")
        return redirect_back(request, "panel:inventory")
    old_price, old_status = listing.price, listing.status
    try:
        change_listing_status(listing, form.cleaned_data["status"])
    except PanelError as exc:
        messages.error(request, str(exc))
        return redirect_back(request, "panel:inventory")
    listing.price = form.cleaned_data["price"]
    listing.save(update_fields=["price", "updated_at"])
    log_action(
        request,
        "inventory.update",
        listing,
        f"{listing}: قیمت {old_price} ← {listing.price}؛ وضعیت {old_status} ← {listing.status}",
    )
    messages.success(request, "ذخیره شد.")
    return redirect_back(request, "panel:inventory")


def _adjusted_price(price, action, amount):
    if action == "price_percent":
        raw = Decimal(price) * (100 + amount) / 100
        new = int((raw / ROUND_TO).to_integral_value()) * ROUND_TO
    else:
        new = int(price) + amount
    return new if MIN_PRICE <= new <= MAX_PRICE else None


@staff_required
@require_POST
def inventory_bulk(request):
    valid_ids = list(_inventory_queryset().values_list("pk", flat=True))
    form = InventoryBulkForm(request.POST, valid_ids=valid_ids)
    if not form.is_valid():
        messages.error(request, "ابتدا آگهی‌ها و عملیات را درست انتخاب کنید. " + " ".join(
            error for errors in form.errors.values() for error in errors
        ))
        return redirect_back(request, "panel:inventory")

    action = form.cleaned_data["action"]
    amount = form.cleaned_data.get("amount")
    listings = list(Listing.objects.filter(pk__in=form.cleaned_data["ids"]))
    done, skipped = 0, 0
    for listing in listings:
        try:
            if action == "publish":
                if listing.status == Listing.Status.PUBLISHED:
                    continue
                change_listing_status(listing, Listing.Status.PUBLISHED)
            elif action == "hide":
                change_listing_status(listing, Listing.Status.DRAFT)
            elif action == "sold":
                change_listing_status(listing, Listing.Status.SOLD)
            elif action in ("feature", "unfeature"):
                if action == "feature" and listing.status != Listing.Status.PUBLISHED:
                    raise PanelError("فقط آگهی منتشرشده ویژه می‌شود.")
                listing.is_featured = action == "feature"
                listing.save(update_fields=["is_featured", "updated_at"])
            else:
                new_price = _adjusted_price(listing.price, action, amount)
                if new_price is None:
                    raise PanelError("قیمت جدید خارج از بازه مجاز است.")
                listing.price = new_price
                listing.save(update_fields=["price", "updated_at"])
            done += 1
        except PanelError:
            skipped += 1
    label = dict(INVENTORY_ACTIONS)[action]
    log_action(request, "inventory.bulk", None, f"{label}: {done} انجام، {skipped} ردشده؛ مقدار={amount}")
    if done:
        messages.success(request, f"«{label}» روی {done} آگهی انجام شد.")
    if skipped:
        messages.warning(request, f"{skipped} آگهی به‌دلیل محدودیت (رزرو، قیمت مجاز یا وضعیت) تغییر نکرد.")
    return redirect_back(request, "panel:inventory")
