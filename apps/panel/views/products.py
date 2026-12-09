from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.catalog.images import attach_images, validate_uploaded_images
from apps.catalog.models import Listing
from apps.catalog.slugs import assign_listing_slug, temporary_listing_slug
from apps.panel.audit import log_action
from apps.panel.forms import ProductFilterForm, ProductForm
from apps.panel.permissions import staff_required
from apps.panel.services import (
    PanelError,
    change_listing_status,
    check_image_count,
    ensure_can_leave_published,
    pending_order_listing_ids,
    reorder_images,
    stock_state,
)
from apps.panel.views.common import filter_form, paginate, redirect_back

STATUS_TABS = [("", "همه"), *Listing.Status.choices]


@staff_required
def product_list(request):
    form, cleaned = filter_form(ProductFilterForm, request)
    queryset = Listing.objects.select_related("brand", "seller", "shop")
    query = cleaned.get("q", "")
    if query:
        queryset = queryset.filter(
            Q(model_name__icontains=query)
            | Q(model_name_en__icontains=query)
            | Q(seller__phone__icontains=query)
            | Q(brand__name__icontains=query)
            | Q(city__icontains=query)
        )
    if cleaned.get("status"):
        queryset = queryset.filter(status=cleaned["status"])
    if cleaned.get("brand"):
        queryset = queryset.filter(brand=cleaned["brand"])
    if cleaned.get("seller_kind"):
        queryset = queryset.filter(seller_kind=cleaned["seller_kind"])
    if cleaned.get("featured"):
        queryset = queryset.filter(is_featured=True)

    page = paginate(request, queryset.order_by("-created_at", "-id"))
    reserved = pending_order_listing_ids([listing.pk for listing in page])
    rows = [{"listing": listing, "stock": stock_state(listing, reserved)} for listing in page]
    counts = dict(Listing.objects.values("status").annotate(total=Count("id")).values_list("status", "total"))
    tabs = [
        {"value": value, "label": label, "count": sum(counts.values()) if not value else counts.get(value, 0)}
        for value, label in STATUS_TABS
    ]
    return render(
        request,
        "panel/products_list.html",
        {"form": form, "page": page, "rows": rows, "tabs": tabs, "active_status": cleaned.get("status", "")},
    )


def _save_listing(request, form, *, creating):
    """Save a validated ProductForm (plus uploaded images). Raises PanelError for rule violations."""
    files = request.FILES.getlist("images")
    image_error = validate_uploaded_images(files)
    if image_error:
        raise PanelError(image_error)
    listing = form.instance
    if not creating:
        check_image_count(listing, files)
        ensure_can_leave_published(Listing.objects.get(pk=listing.pk), form.cleaned_data["status"])
    with transaction.atomic():
        listing = form.save(commit=False)
        if creating:
            listing.slug = temporary_listing_slug()
        listing.save()
        if creating:
            assign_listing_slug(listing)
            listing.save(update_fields=["slug"])
        attach_images(listing, files)
    return listing


@staff_required
def product_create(request):
    form = ProductForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            listing = _save_listing(request, form, creating=True)
        except PanelError as exc:
            form.add_error(None, str(exc))
        else:
            log_action(request, "product.create", listing, f"{listing} — {listing.price} تومان")
            messages.success(request, "آگهی ساخته شد.")
            return redirect("panel:product_edit", pk=listing.pk)
    return render(request, "panel/product_form.html", {"form": form, "title": "افزودن محصول", "listing": None})


@staff_required
def product_edit(request, pk):
    listing = get_object_or_404(Listing.objects.select_related("brand", "seller", "shop"), pk=pk)
    old_price, old_status = listing.price, listing.status
    form = ProductForm(request.POST or None, instance=listing)
    if request.method == "POST" and form.is_valid():
        try:
            listing = _save_listing(request, form, creating=False)
        except PanelError as exc:
            form.add_error(None, str(exc))
        else:
            changes = []
            if listing.price != old_price:
                changes.append(f"قیمت {old_price} ← {listing.price}")
            if listing.status != old_status:
                changes.append(f"وضعیت {old_status} ← {listing.status}")
            log_action(request, "product.update", listing, f"{listing}. " + "؛ ".join(changes))
            messages.success(request, "تغییرها ذخیره شد.")
            return redirect("panel:product_edit", pk=listing.pk)
    images = listing.images.all()
    return render(
        request,
        "panel/product_form.html",
        {"form": form, "title": f"ویرایش {listing}", "listing": listing, "images": images},
    )


ACTIONS = {
    "approve": (Listing.Status.PUBLISHED, {Listing.Status.PENDING, Listing.Status.REJECTED, Listing.Status.DRAFT}),
    "reject": (Listing.Status.REJECTED, {Listing.Status.PENDING, Listing.Status.PUBLISHED, Listing.Status.DRAFT}),
    "hide": (Listing.Status.DRAFT, {Listing.Status.PUBLISHED}),
}


@staff_required
@require_POST
def product_action(request, pk):
    listing = get_object_or_404(Listing, pk=pk)
    action = request.POST.get("action", "")
    try:
        if action in ACTIONS:
            target, allowed_from = ACTIONS[action]
            if listing.status not in allowed_from:
                raise PanelError("این عملیات برای وضعیت فعلی آگهی مجاز نیست.")
            change_listing_status(listing, target)
        elif action in ("feature", "unfeature"):
            if action == "feature" and listing.status != Listing.Status.PUBLISHED:
                raise PanelError("فقط آگهی منتشرشده می‌تواند ویژه شود.")
            listing.is_featured = action == "feature"
            listing.save(update_fields=["is_featured", "updated_at"])
        else:
            raise PanelError("عملیات نامعتبر است.")
    except PanelError as exc:
        messages.error(request, str(exc))
    else:
        log_action(request, f"product.{action}", listing, str(listing))
        messages.success(request, "انجام شد.")
    return redirect_back(request, "panel:products")


@staff_required
@require_POST
def product_delete(request, pk):
    listing = get_object_or_404(Listing, pk=pk)
    if pk in pending_order_listing_ids([pk]):
        messages.error(request, "این آگهی در سفارش در انتظار پرداخت است و فعلاً حذف نمی‌شود.")
        return redirect("panel:product_edit", pk=pk)
    label = str(listing)
    log_action(request, "product.delete", listing, label)
    listing.delete()
    messages.success(request, f"«{label}» حذف شد. سفارش‌های قبلی همچنان نگه‌داری می‌شوند.")
    return redirect("panel:products")


@staff_required
@require_POST
def product_images(request, pk):
    listing = get_object_or_404(Listing, pk=pk)
    action = request.POST.get("action", "")
    try:
        if action == "upload":
            files = request.FILES.getlist("images")
            if not files:
                raise PanelError("فایلی انتخاب نشده است.")
            error = validate_uploaded_images(files)
            if error:
                raise PanelError(error)
            check_image_count(listing, files)
            attach_images(listing, files)
            log_action(request, "product.images.upload", listing, f"{len(files)} تصویر")
            messages.success(request, "تصویرها اضافه شد.")
        elif action in ("delete", "cover", "up", "down"):
            try:
                image_id = int(request.POST.get("image_id", ""))
            except ValueError:
                raise PanelError("تصویر نامعتبر است.")
            if action == "delete":
                image = listing.images.filter(pk=image_id).first()
                if image is None:
                    raise PanelError("تصویر پیدا نشد.")
                image.delete()
                messages.success(request, "تصویر حذف شد.")
            else:
                reorder_images(listing, image_id, action)
                messages.success(request, "ترتیب تصویرها تغییر کرد.")
            log_action(request, f"product.images.{action}", listing, f"تصویر {image_id}")
        else:
            raise PanelError("عملیات نامعتبر است.")
    except PanelError as exc:
        messages.error(request, str(exc))
    return redirect("panel:product_edit", pk=listing.pk)
