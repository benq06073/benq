from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.catalog.models import Brand, Listing, ListingPriceHistory


User = get_user_model()


class ListingPriceHistoryTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(phone="09120001111", password="x")
        self.brand = Brand.objects.create(name="Samsung", slug="samsung", group="android")
        self.listing = Listing.objects.create(
            seller=self.user,
            brand=self.brand,
            model_name="Galaxy A56",
            slug="bq-price-hist-a56",
            storage_gb=256,
            ram_gb=8,
            color="مشکی",
            condition=Listing.Condition.LIKE_NEW,
            repair_status=Listing.RepairStatus.ORIGINAL,
            registry_status=Listing.RegistryStatus.REGISTERED,
            price=Decimal("50000000"),
            city="تهران",
            description="تست تاریخچه قیمت",
            seller_kind=Listing.SellerKind.PERSONAL,
            status=Listing.Status.PUBLISHED,
            published_at=timezone.now(),
        )

    def test_create_records_initial_price(self):
        rows = list(ListingPriceHistory.objects.filter(listing=self.listing))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].price, Decimal("50000000"))

    def test_price_change_appends_history(self):
        self.listing.price = Decimal("48000000")
        self.listing.save()
        prices = list(
            ListingPriceHistory.objects.filter(listing=self.listing)
            .order_by("recorded_at", "id")
            .values_list("price", flat=True)
        )
        self.assertEqual(prices, [Decimal("50000000"), Decimal("48000000")])

    def test_price_change_keeps_previous_when_history_missing(self):
        ListingPriceHistory.objects.filter(listing=self.listing).delete()
        self.listing.price = Decimal("47000000")
        self.listing.save()
        prices = list(
            ListingPriceHistory.objects.filter(listing=self.listing)
            .order_by("recorded_at", "id")
            .values_list("price", flat=True)
        )
        self.assertEqual(prices, [Decimal("50000000"), Decimal("47000000")])

    def test_range_includes_previous_price_baseline(self):
        old = timezone.now() - timedelta(days=40)
        ListingPriceHistory.objects.filter(listing=self.listing).update(recorded_at=old)
        self.listing.price = Decimal("52000000")
        self.listing.save()

        url = reverse("catalog:price_history", kwargs={"slug": self.listing.slug})
        response = self.client.get(url, {"range": "30d"})
        self.assertEqual(response.status_code, 200)
        prices = [point["price"] for point in response.json()["points"]]
        self.assertEqual(prices[0], 50000000)
        self.assertEqual(prices[-1], 52000000)

    def test_same_price_save_does_not_duplicate(self):
        self.listing.city = "اصفهان"
        self.listing.save()
        self.assertEqual(ListingPriceHistory.objects.filter(listing=self.listing).count(), 1)

    def test_history_api_is_listing_scoped(self):
        other = Listing.objects.create(
            seller=self.user,
            brand=self.brand,
            model_name="Galaxy A36",
            slug="bq-price-hist-a36",
            storage_gb=256,
            ram_gb=8,
            color="آبی",
            condition=Listing.Condition.GOOD,
            repair_status=Listing.RepairStatus.ORIGINAL,
            registry_status=Listing.RegistryStatus.REGISTERED,
            price=Decimal("30000000"),
            city="تهران",
            description="آگهی دیگر",
            seller_kind=Listing.SellerKind.PERSONAL,
            status=Listing.Status.PUBLISHED,
            published_at=timezone.now(),
        )
        self.listing.price = Decimal("51000000")
        self.listing.save()

        url = reverse("catalog:price_history", kwargs={"slug": self.listing.slug})
        response = self.client.get(url, {"range": "all"})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["slug"], self.listing.slug)
        self.assertTrue(payload["has_history"])
        self.assertEqual(payload["current"], 51000000)
        self.assertTrue(all(p["price"] in (50000000, 51000000) for p in payload["points"]))
        self.assertFalse(any(p["price"] == 30000000 for p in payload["points"]))
        self.assertEqual(ListingPriceHistory.objects.filter(listing=other).count(), 1)

    def test_detail_includes_price_history_controls(self):
        url = reverse("catalog:detail", kwargs={"slug": self.listing.slug})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "data-price-history-open")
        self.assertContains(response, "نمودار قیمت")
        self.assertContains(response, reverse("catalog:price_history", kwargs={"slug": self.listing.slug}))
