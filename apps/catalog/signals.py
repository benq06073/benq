from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from apps.catalog.models import Brand, Listing, ListingImage, ListingPriceHistory


def _replace_file(previous_file, current_file):
    if previous_file and previous_file.name and previous_file != current_file:
        previous_file.delete(save=False)


@receiver(pre_save, sender=Listing)
def cache_listing_price_before_save(sender, instance, **kwargs):
    instance._price_history_previous = None
    if not instance.pk:
        return
    previous = Listing.objects.filter(pk=instance.pk).values_list("price", flat=True).first()
    instance._price_history_previous = previous


@receiver(post_save, sender=Listing)
def record_listing_price_history(sender, instance, created, **kwargs):
    """Store a real price snapshot on create or when price actually changes.

    On change, the previous price is kept on the chart (if missing) and then
    the new price is appended — so the line always shows before → after.
    """
    if instance.price is None:
        return
    if created:
        ListingPriceHistory.objects.create(listing=instance, price=instance.price)
        return
    previous = getattr(instance, "_price_history_previous", None)
    if previous is None or previous == instance.price:
        return

    latest = (
        ListingPriceHistory.objects.filter(listing_id=instance.pk)
        .order_by("-recorded_at", "-id")
        .first()
    )
    if latest is None or latest.price != previous:
        ListingPriceHistory.objects.create(listing=instance, price=previous)
    ListingPriceHistory.objects.create(listing=instance, price=instance.price)


@receiver(pre_save, sender=ListingImage)
def replace_listing_file(sender, instance, **kwargs):
    if not instance.pk:
        return
    try:
        previous = ListingImage.objects.get(pk=instance.pk)
    except ListingImage.DoesNotExist:
        return
    _replace_file(previous.image, instance.image)


@receiver(post_delete, sender=ListingImage)
def remove_listing_file(sender, instance, **kwargs):
    if instance.image:
        instance.image.delete(save=False)


@receiver(pre_save, sender=Brand)
def replace_brand_logo(sender, instance, **kwargs):
    if not instance.pk:
        return
    try:
        previous = Brand.objects.get(pk=instance.pk)
    except Brand.DoesNotExist:
        return
    _replace_file(previous.logo, instance.logo)


@receiver(post_delete, sender=Brand)
def remove_brand_logo(sender, instance, **kwargs):
    if instance.logo:
        instance.logo.delete(save=False)
