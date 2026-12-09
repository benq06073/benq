from django.db import migrations
from django.utils import timezone


def backfill_current_prices(apps, schema_editor):
    """One real current-price snapshot per listing that has no history yet."""
    Listing = apps.get_model("catalog", "Listing")
    ListingPriceHistory = apps.get_model("catalog", "ListingPriceHistory")
    existing = set(
        ListingPriceHistory.objects.order_by().values_list("listing_id", flat=True).distinct()
    )
    now = timezone.now()
    rows = []
    for listing in Listing.objects.exclude(pk__in=existing).only("id", "price", "created_at"):
        rows.append(
            ListingPriceHistory(
                listing_id=listing.pk,
                price=listing.price,
                recorded_at=listing.created_at or now,
            )
        )
    if rows:
        ListingPriceHistory.objects.bulk_create(rows, batch_size=500)


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0005_listing_price_history"),
    ]

    operations = [
        migrations.RunPython(backfill_current_prices, noop_reverse),
    ]
