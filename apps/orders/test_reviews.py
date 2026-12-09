from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Brand, Listing
from apps.core.templatetags.benq import stars
from apps.catalog.test_dashboard import make_listing, make_user
from apps.orders.models import Order, OrderItem, SellerReview
from apps.orders.reviews import seller_rating_summary
from apps.shops.models import Shop


def make_order(buyer, listings, status=Order.Status.PAID):
    order = Order.objects.create(
        buyer=buyer,
        status=status,
        total=sum(listing.price for listing in listings),
        recipient_name="علی رضایی",
        phone="09120000000",
        city="تهران",
        address="خیابان ولیعصر، پلاک ۱۰، واحد ۲",
        paid_at=timezone.now() if status == Order.Status.PAID else None,
    )
    for listing in listings:
        OrderItem.objects.create(
            order=order,
            listing=listing,
            seller=listing.seller,
            title=str(listing),
            price=listing.price,
        )
    return order


class ReviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.brand = Brand.objects.create(name="Apple", slug="apple", group="apple")
        cls.seller = make_user("09120003001")
        cls.second_seller = make_user("09120003002")
        cls.outsider_seller = make_user("09120003003")
        cls.buyer = make_user("09120003004", User.Role.BUYER)
        cls.other_buyer = make_user("09120003005", User.Role.BUYER)
        cls.first = make_listing(cls.seller, cls.brand, "rv-first", Listing.Status.SOLD)
        cls.second = make_listing(cls.second_seller, cls.brand, "rv-second", Listing.Status.SOLD)
        cls.order = make_order(cls.buyer, [cls.first, cls.second])

    def review_url(self, order=None, seller=None):
        order = order or self.order
        seller = seller or self.seller
        return reverse("orders:review", args=[order.number, seller.pk])

    def test_buyer_can_rate_seller_of_paid_order(self):
        self.client.force_login(self.buyer)
        response = self.client.post(self.review_url(), {"rating": "5", "comment": "  معامله عالی بود  "})
        self.assertRedirects(response, self.order.get_absolute_url())
        review = SellerReview.objects.get()
        self.assertEqual((review.order, review.seller, review.buyer), (self.order, self.seller, self.buyer))
        self.assertEqual(review.rating, 5)
        self.assertEqual(review.comment, "معامله عالی بود")

    def test_comment_is_optional(self):
        self.client.force_login(self.buyer)
        self.client.post(self.review_url(), {"rating": "3"})
        self.assertEqual(SellerReview.objects.get().comment, "")

    def test_each_seller_in_order_can_be_rated_once(self):
        self.client.force_login(self.buyer)
        self.client.post(self.review_url(seller=self.seller), {"rating": "5"})
        self.client.post(self.review_url(seller=self.second_seller), {"rating": "2"})
        self.assertEqual(SellerReview.objects.count(), 2)

    def test_login_required(self):
        response = self.client.post(self.review_url(), {"rating": "5"})
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])
        self.assertFalse(SellerReview.objects.exists())

    def test_requires_post(self):
        self.client.force_login(self.buyer)
        self.assertEqual(self.client.get(self.review_url()).status_code, 405)

    def test_unpaid_order_cannot_be_reviewed(self):
        pending = make_order(self.buyer, [self.first], status=Order.Status.PENDING_PAYMENT)
        self.client.force_login(self.buyer)
        response = self.client.post(self.review_url(order=pending), {"rating": "5"})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(SellerReview.objects.exists())

    def test_only_the_buyer_can_review(self):
        self.client.force_login(self.other_buyer)
        response = self.client.post(self.review_url(), {"rating": "5"})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(SellerReview.objects.exists())

    def test_seller_who_is_not_in_the_order_cannot_be_rated(self):
        self.client.force_login(self.buyer)
        response = self.client.post(self.review_url(seller=self.outsider_seller), {"rating": "5"})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(SellerReview.objects.exists())

    def test_second_review_for_same_order_and_seller_is_rejected(self):
        self.client.force_login(self.buyer)
        self.client.post(self.review_url(), {"rating": "5"})
        self.client.post(self.review_url(), {"rating": "1"})
        review = SellerReview.objects.get()
        self.assertEqual(review.rating, 5)

    def test_invalid_input_is_rejected(self):
        self.client.force_login(self.buyer)
        for payload in (
            {},
            {"rating": "0"},
            {"rating": "6"},
            {"rating": "abc"},
            {"rating": "4", "comment": "ب" * 501},
        ):
            with self.subTest(payload=payload):
                self.client.post(self.review_url(), payload)
                self.assertFalse(SellerReview.objects.exists())

    def test_database_rejects_out_of_range_rating(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            SellerReview.objects.create(order=self.order, seller=self.seller, buyer=self.buyer, rating=6)

    def test_order_page_shows_form_then_saved_review(self):
        self.client.force_login(self.buyer)
        page = self.client.get(self.order.get_absolute_url())
        self.assertContains(page, "ثبت امتیاز")
        self.assertContains(page, self.review_url())

        self.client.post(self.review_url(seller=self.seller), {"rating": "4", "comment": "خوب بود"})
        page = self.client.get(self.order.get_absolute_url())
        self.assertContains(page, "امتیاز شما:")
        self.assertContains(page, 'aria-label="۴ از ۵"')
        self.assertContains(page, "خوب بود")

    def test_unpaid_order_page_has_no_review_form(self):
        pending = make_order(self.buyer, [self.first], status=Order.Status.PENDING_PAYMENT)
        self.client.force_login(self.buyer)
        self.assertNotContains(self.client.get(pending.get_absolute_url()), "ثبت امتیاز")

    def test_comment_is_escaped_in_pages(self):
        self.client.force_login(self.buyer)
        self.client.post(
            self.review_url(),
            {"rating": "5", "comment": "<script>alert(1)</script>"},
        )
        page = self.client.get(self.order.get_absolute_url())
        self.assertNotContains(page, "<script>alert(1)</script>")
        self.assertContains(page, "&lt;script&gt;alert(1)&lt;/script&gt;")


class SeedReviewsCommandTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.brand = Brand.objects.create(name="Xiaomi", slug="xiaomi", group="xiaomi")
        cls.seller_a = make_user("09120005001")
        cls.seller_b = make_user("09120005002")
        cls.listing_a = make_listing(cls.seller_a, cls.brand, "seed-a", Listing.Status.PUBLISHED)
        cls.listing_b = make_listing(cls.seller_b, cls.brand, "seed-b", Listing.Status.PUBLISHED)
        cls.pending = make_listing(make_user("09120005003"), cls.brand, "seed-pending", Listing.Status.PENDING)

    @override_settings(DEBUG=True)
    def test_creates_reviews_for_sellers_with_public_listings_only(self):
        call_command("seed_reviews", stdout=StringIO())
        self.assertEqual(SellerReview.objects.filter(seller=self.seller_a).count(), 3)
        self.assertEqual(SellerReview.objects.filter(seller=self.seller_b).count(), 3)
        self.assertEqual(SellerReview.objects.count(), 6)

        page = self.client.get(self.listing_a.get_absolute_url())
        self.assertContains(page, "نظر خریداران درباره این فروشنده")
        self.assertContains(page, "(۳ نظر)")

    @override_settings(DEBUG=True)
    def test_is_idempotent(self):
        call_command("seed_reviews", stdout=StringIO())
        call_command("seed_reviews", stdout=StringIO())
        self.assertEqual(SellerReview.objects.count(), 6)

    @override_settings(DEBUG=True)
    def test_does_not_change_listings_or_block_cart(self):
        call_command("seed_reviews", stdout=StringIO())
        self.listing_a.refresh_from_db()
        self.assertEqual(self.listing_a.status, Listing.Status.PUBLISHED)
        self.assertFalse(OrderItem.objects.exclude(listing=None).exists())

        buyer = make_user("09120005009", User.Role.BUYER)
        self.client.force_login(buyer)
        self.client.post(reverse("orders:cart_add", args=[self.listing_a.slug]))
        self.assertEqual(buyer.cart_items.count(), 1)

    @override_settings(DEBUG=True)
    def test_remove_deletes_only_demo_data(self):
        real_buyer = make_user("09120005010", User.Role.BUYER)
        real_order = make_order(real_buyer, [self.listing_a])
        SellerReview.objects.create(order=real_order, seller=self.seller_a, buyer=real_buyer, rating=5, comment="واقعی")

        call_command("seed_reviews", stdout=StringIO())
        call_command("seed_reviews", "--remove", stdout=StringIO())

        self.assertEqual(SellerReview.objects.count(), 1)
        self.assertEqual(SellerReview.objects.get().comment, "واقعی")
        self.assertFalse(User.objects.filter(phone__startswith="091250000").exists())
        self.assertTrue(User.objects.filter(pk=real_buyer.pk).exists())

    @override_settings(DEBUG=False)
    def test_refuses_to_run_when_debug_is_off(self):
        with self.assertRaises(CommandError):
            call_command("seed_reviews", stdout=StringIO())
        self.assertFalse(SellerReview.objects.exists())


class StarsFilterTests(SimpleTestCase):
    def test_whole_rating_fills_matching_share(self):
        html = stars(4)
        self.assertIn("--fill: 80.0%", html)
        self.assertIn('aria-label="۴ از ۵"', html)

    def test_average_fills_star_partially(self):
        html = stars(4.5)
        self.assertIn("--fill: 90.0%", html)
        self.assertIn('aria-label="۴.۵ از ۵"', html)

    def test_values_are_clamped_and_bad_input_is_empty_stars(self):
        self.assertIn("--fill: 100.0%", stars(9))
        self.assertIn("--fill: 0.0%", stars(-3))
        self.assertIn("--fill: 0.0%", stars("abc"))
        self.assertIn("--fill: 0.0%", stars(None))


class RatingSummaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.brand = Brand.objects.create(name="Samsung", slug="samsung", group="samsung")
        cls.seller = make_user("09120004001")
        cls.buyer_a = make_user("09120004002", User.Role.BUYER)
        cls.buyer_b = make_user("09120004003", User.Role.BUYER)
        cls.sold_a = make_listing(cls.seller, cls.brand, "sum-sold-a", Listing.Status.SOLD)
        cls.sold_b = make_listing(cls.seller, cls.brand, "sum-sold-b", Listing.Status.SOLD)
        cls.live = make_listing(cls.seller, cls.brand, "sum-live", Listing.Status.PUBLISHED)
        cls.order_a = make_order(cls.buyer_a, [cls.sold_a])
        cls.order_b = make_order(cls.buyer_b, [cls.sold_b])

    def test_summary_without_reviews(self):
        summary = seller_rating_summary(self.seller)
        self.assertEqual(summary["count"], 0)
        self.assertIsNone(summary["average"])

    def test_summary_and_listing_page_show_average(self):
        SellerReview.objects.create(order=self.order_a, seller=self.seller, buyer=self.buyer_a, rating=5)
        SellerReview.objects.create(order=self.order_b, seller=self.seller, buyer=self.buyer_b, rating=4)
        summary = seller_rating_summary(self.seller)
        self.assertEqual(summary["count"], 2)
        self.assertEqual(summary["average_text"], "4.5")

        page = self.client.get(self.live.get_absolute_url())
        self.assertContains(page, "امتیاز فروشنده")
        self.assertContains(page, "(۲ نظر)")

    def test_listing_page_hides_rating_without_reviews(self):
        page = self.client.get(self.live.get_absolute_url())
        self.assertNotContains(page, "امتیاز فروشنده")

    def test_shop_page_shows_rating_and_recent_comments(self):
        shop_user = make_user("09120004010", User.Role.SHOP)
        shop = Shop.objects.create(owner=shop_user, name="فروشگاه آزمایشی", city="تهران", status=Shop.Status.APPROVED)
        shop_listing = make_listing(
            shop_user,
            self.brand,
            "sum-shop-sold",
            Listing.Status.SOLD,
            seller_kind=Listing.SellerKind.SHOP,
            shop=shop,
        )
        order = make_order(self.buyer_a, [shop_listing])
        SellerReview.objects.create(
            order=order, seller=shop_user, buyer=self.buyer_a, rating=5, comment="ارسال سریع و بسته‌بندی عالی"
        )

        page = self.client.get(shop.get_absolute_url())
        self.assertContains(page, "امتیاز فروشگاه")
        self.assertContains(page, "ارسال سریع و بسته‌بندی عالی")
