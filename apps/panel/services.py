"""Rules shared by several panel views (listing state changes, stock, image handling)."""

from django.db import transaction
from django.utils import timezone

from apps.catalog.images import MAX_IMAGES
from apps.catalog.models import Listing, ListingImage
from apps.orders.models import Order, OrderItem


class PanelError(Exception):
    """A staff action is not allowed right now; the message is shown to the staff member."""


def pending_order_listing_ids(listing_ids=None):
    """Listings currently reserved by an unpaid order (a buyer may be on the gateway page right now).

    Pass `listing_ids` to limit the lookup; None checks every listing.
    """
    items = OrderItem.objects.filter(order__status=Order.Status.PENDING_PAYMENT, listing__isnull=False)
    if listing_ids is not None:
        items = items.filter(listing_id__in=list(listing_ids))
    return set(items.values_list("listing_id", flat=True))


def stock_state(listing, reserved_ids):
    """(code, label) describing availability, used for the inventory view."""
    if listing.status == Listing.Status.SOLD:
        return "sold", "فروخته شده"
    if listing.pk in reserved_ids:
        return "reserved", "رزرو (در انتظار پرداخت)"
    if listing.status == Listing.Status.PUBLISHED:
        return "available", "موجود"
    return "inactive", "غیرفعال"


def ensure_can_leave_published(listing, new_status):
    if listing.status == Listing.Status.PUBLISHED and new_status != Listing.Status.PUBLISHED:
        if listing.pk in pending_order_listing_ids([listing.pk]):
            raise PanelError("این آگهی در یک سفارش در انتظار پرداخت است؛ بعد از پرداخت یا انقضای سفارش دوباره تلاش کنید.")


def change_listing_status(listing, new_status):
    """Apply a status change with the same side effects everywhere (publish date, featured flag)."""
    valid = {value for value, _label in Listing.Status.choices}
    if new_status not in valid:
        raise PanelError("وضعیت نامعتبر است.")
    if new_status == listing.status:
        return listing
    ensure_can_leave_published(listing, new_status)
    listing.status = new_status
    fields = ["status", "updated_at"]
    if new_status == Listing.Status.PUBLISHED and listing.published_at is None:
        listing.published_at = timezone.now()
        fields.append("published_at")
    if new_status != Listing.Status.PUBLISHED and listing.is_featured:
        listing.is_featured = False
        fields.append("is_featured")
    listing.save(update_fields=fields)
    return listing


def check_image_count(listing, new_files):
    total = (listing.images.count() if listing is not None and listing.pk else 0) + len(new_files)
    if total > MAX_IMAGES:
        raise PanelError(f"هر آگهی حداکثر {MAX_IMAGES} تصویر می‌تواند داشته باشد.")


@transaction.atomic
def reorder_images(listing, image_id, action):
    images = list(listing.images.select_for_update().order_by("sort_order", "id"))
    ids = [image.pk for image in images]
    if image_id not in ids:
        raise PanelError("تصویر پیدا نشد.")
    index = ids.index(image_id)
    if action == "cover":
        images.insert(0, images.pop(index))
    elif action == "up" and index > 0:
        images[index - 1], images[index] = images[index], images[index - 1]
    elif action == "down" and index < len(images) - 1:
        images[index + 1], images[index] = images[index], images[index + 1]
    for position, image in enumerate(images, start=1):
        if image.sort_order != position:
            ListingImage.objects.filter(pk=image.pk).update(sort_order=position)
