from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Brand, Listing


def make_user(phone, role=User.Role.PERSONAL):
    return User.objects.create_user(phone=phone, password="test-pass-123", role=role)


def make_listing(seller, brand, slug, status, **extra):
    values = {
        "seller": seller,
        "brand": brand,
        "model_name": "iPhone 13",
        "model_name_en": "iPhone 13",
        "slug": slug,
        "storage_gb": 128,
        "ram_gb": 4,
        "color": "مشکی",
        "color_hex": "#1c1c1e",
        "condition": Listing.Condition.GOOD,
        "repair_status": Listing.RepairStatus.ORIGINAL,
        "registry_status": Listing.RegistryStatus.REGISTERED,
        "price": 25_000_000,
        "city": "تهران",
        "description": "توضیحات تست برای آگهی فروش گوشی موبایل",
        "seller_kind": Listing.SellerKind.PERSONAL,
        "status": status,
        "published_at": timezone.now() if status == Listing.Status.PUBLISHED else None,
    }
    values.update(extra)
    return Listing.objects.create(**values)


class SellerDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.brand = Brand.objects.create(name="Apple", slug="apple", group="apple")
        cls.seller = make_user("09120000001")
        cls.other = make_user("09120000002")
        cls.published = make_listing(cls.seller, cls.brand, "iphone-a", Listing.Status.PUBLISHED, storage_gb=256)
        cls.pending = make_listing(cls.seller, cls.brand, "iphone-b", Listing.Status.PENDING, storage_gb=128)

    def test_mark_sold_moves_published_listing_to_sold(self):
        self.client.force_login(self.seller)
        response = self.client.post(reverse("catalog:mark_sold", args=[self.published.slug]))
        self.assertRedirects(response, reverse("catalog:mine"))
        self.published.refresh_from_db()
        self.assertEqual(self.published.status, Listing.Status.SOLD)
        self.assertFalse(self.published.is_featured)

    def test_mark_sold_rejects_non_published_listing(self):
        self.client.force_login(self.seller)
        self.client.post(reverse("catalog:mark_sold", args=[self.pending.slug]))
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.status, Listing.Status.PENDING)

    def test_mark_sold_requires_owner(self):
        self.client.force_login(self.other)
        response = self.client.post(reverse("catalog:mark_sold", args=[self.published.slug]))
        self.assertEqual(response.status_code, 404)
        self.published.refresh_from_db()
        self.assertEqual(self.published.status, Listing.Status.PUBLISHED)

    def test_mark_sold_requires_post(self):
        self.client.force_login(self.seller)
        response = self.client.get(reverse("catalog:mark_sold", args=[self.published.slug]))
        self.assertEqual(response.status_code, 405)

    def test_sold_listing_is_hidden_from_public_pages(self):
        self.client.force_login(self.seller)
        self.client.post(reverse("catalog:mark_sold", args=[self.published.slug]))
        self.client.logout()

        self.assertEqual(self.client.get(reverse("catalog:detail", args=[self.published.slug])).status_code, 404)
        list_response = self.client.get(reverse("catalog:list"))
        self.assertNotContains(list_response, self.published.slug)

    def test_dashboard_status_tab_filters_listings(self):
        self.client.force_login(self.seller)
        response = self.client.get(reverse("catalog:mine"), {"status": "pending"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["listings"]), [self.pending])
        self.assertEqual(response.context["active"], "pending")

    def test_dashboard_unknown_status_falls_back_to_all(self):
        self.client.force_login(self.seller)
        response = self.client.get(reverse("catalog:mine"), {"status": "bogus"})
        self.assertEqual(response.context["active"], "all")
        self.assertEqual(len(response.context["listings"]), 2)

    def test_dashboard_stats_count_each_status(self):
        self.client.force_login(self.seller)
        response = self.client.get(reverse("catalog:mine"))
        stats = {stat["key"]: stat["count"] for stat in response.context["stats"]}
        self.assertEqual(stats["all"], 2)
        self.assertEqual(stats["published"], 1)
        self.assertEqual(stats["pending"], 1)
        self.assertEqual(stats["sold"], 0)


class ListingSearchFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.brand = Brand.objects.create(name="Samsung", slug="samsung", group="samsung")
        cls.seller = make_user("09120000011")
        cls.s24 = make_listing(
            cls.seller, cls.brand, "s24-personal", Listing.Status.PUBLISHED,
            storage_gb=256, ram_gb=8, condition=Listing.Condition.LIKE_NEW,
            model_name="Galaxy S24", model_name_en="Galaxy S24",
        )
        cls.a54 = make_listing(
            cls.seller, cls.brand, "a54-personal", Listing.Status.PUBLISHED,
            storage_gb=128, ram_gb=6, condition=Listing.Condition.FAIR,
            model_name="Galaxy A54", model_name_en="Galaxy A54",
        )

    def results(self, **params):
        response = self.client.get(reverse("catalog:list"), params)
        self.assertEqual(response.status_code, 200)
        return list(response.context["page"].object_list)

    def test_storage_filter(self):
        self.assertEqual(self.results(storage_gb="256"), [self.s24])

    def test_ram_filter(self):
        self.assertEqual(self.results(ram_gb="6"), [self.a54])

    def test_condition_filter(self):
        self.assertEqual(self.results(condition=Listing.Condition.LIKE_NEW), [self.s24])

    def test_seller_kind_filter(self):
        self.assertEqual(len(self.results(seller_kind=Listing.SellerKind.PERSONAL)), 2)
        self.assertEqual(self.results(seller_kind=Listing.SellerKind.SHOP), [])

    def test_model_filter_matches_english_name(self):
        self.assertEqual(self.results(model="a54"), [self.a54])

    def test_invalid_storage_value_does_not_crash(self):
        response = self.client.get(reverse("catalog:list"), {"storage_gb": "999"})
        self.assertEqual(response.status_code, 200)
