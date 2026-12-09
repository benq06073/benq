from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.models import Brand, Favorite, Listing
from apps.catalog.test_dashboard import make_listing, make_user


class FavoriteToggleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.brand = Brand.objects.create(name="Apple", slug="apple", group="apple")
        cls.seller = make_user("09120001001")
        cls.buyer = make_user("09120001002", User.Role.BUYER)
        cls.published = make_listing(cls.seller, cls.brand, "fav-published", Listing.Status.PUBLISHED)
        cls.pending = make_listing(cls.seller, cls.brand, "fav-pending", Listing.Status.PENDING)

    def toggle_url(self, listing):
        return reverse("catalog:favorite_toggle", args=[listing.slug])

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.post(self.toggle_url(self.published))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])
        self.assertFalse(Favorite.objects.exists())

    def test_toggle_adds_and_then_removes_favorite(self):
        self.client.force_login(self.buyer)
        self.client.post(self.toggle_url(self.published))
        self.assertTrue(Favorite.objects.filter(user=self.buyer, listing=self.published).exists())

        self.client.post(self.toggle_url(self.published))
        self.assertFalse(Favorite.objects.filter(user=self.buyer, listing=self.published).exists())

    def test_toggle_requires_post(self):
        self.client.force_login(self.buyer)
        response = self.client.get(self.toggle_url(self.published))
        self.assertEqual(response.status_code, 405)
        self.assertFalse(Favorite.objects.exists())

    def test_owner_cannot_favorite_own_listing(self):
        self.client.force_login(self.seller)
        response = self.client.post(self.toggle_url(self.published))
        self.assertRedirects(response, self.published.get_absolute_url())
        self.assertFalse(Favorite.objects.exists())

    def test_non_public_listing_cannot_be_favorited(self):
        self.client.force_login(self.buyer)
        response = self.client.post(self.toggle_url(self.pending))
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Favorite.objects.exists())

    def test_database_rejects_duplicate_favorite(self):
        Favorite.objects.create(user=self.buyer, listing=self.published)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Favorite.objects.create(user=self.buyer, listing=self.published)

    def test_detail_page_shows_toggle_label_for_state(self):
        self.client.force_login(self.buyer)
        detail_url = self.published.get_absolute_url()
        self.assertContains(self.client.get(detail_url), "افزودن به علاقه‌مندی‌ها")

        Favorite.objects.create(user=self.buyer, listing=self.published)
        self.assertContains(self.client.get(detail_url), "حذف از علاقه‌مندی‌ها")


class FavoriteListTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.brand = Brand.objects.create(name="Samsung", slug="samsung", group="samsung")
        cls.seller = make_user("09120002001")
        cls.buyer = make_user("09120002002", User.Role.BUYER)
        cls.other_buyer = make_user("09120002003", User.Role.BUYER)
        cls.published = make_listing(cls.seller, cls.brand, "fav-list-published", Listing.Status.PUBLISHED)
        cls.pending = make_listing(cls.seller, cls.brand, "fav-list-pending", Listing.Status.PENDING)
        cls.sold = make_listing(cls.seller, cls.brand, "fav-list-sold", Listing.Status.SOLD)

    def test_requires_login(self):
        response = self.client.get(reverse("catalog:favorites"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_shows_only_own_public_favorites(self):
        Favorite.objects.create(user=self.buyer, listing=self.published)
        Favorite.objects.create(user=self.buyer, listing=self.pending)
        Favorite.objects.create(user=self.buyer, listing=self.sold)
        Favorite.objects.create(user=self.other_buyer, listing=self.published)

        self.client.force_login(self.buyer)
        response = self.client.get(reverse("catalog:favorites"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page"].paginator.count, 1)
        self.assertContains(response, self.published.slug)
        self.assertNotContains(response, self.pending.slug)
        self.assertNotContains(response, self.sold.slug)

    def test_empty_state_for_user_without_favorites(self):
        self.client.force_login(self.buyer)
        response = self.client.get(reverse("catalog:favorites"))
        self.assertContains(response, "هنوز آگهی‌ای را به علاقه‌مندی‌ها اضافه نکرده‌اید")
