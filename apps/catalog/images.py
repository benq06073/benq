from django.core.exceptions import ValidationError

from apps.catalog.models import ListingImage
from apps.catalog.validators import validate_listing_image

MAX_IMAGES = 6


def validate_uploaded_images(files):
    if len(files) > MAX_IMAGES:
        return "حداکثر ۶ تصویر می‌توانید بارگذاری کنید."
    for uploaded in files:
        try:
            validate_listing_image(uploaded)
        except ValidationError as exc:
            return " ".join(exc.messages)
    return None


def attach_images(listing, files):
    start = listing.images.count()
    for offset, uploaded in enumerate(files, start=1):
        ListingImage.objects.create(
            listing=listing,
            image=uploaded,
            sort_order=start + offset,
        )
