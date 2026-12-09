import csv
import io
from datetime import timedelta

from django.contrib.auth.models import Permission
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Brand, Listing
from apps.catalog.test_dashboard import make_listing, make_user
from apps.content.models import Banner, SiteText
from apps.content.texts import get_text
from apps.orders.models import CartItem, Coupon, Order, Payment, SellerReview, ShippingEvent
from apps.orders.reviews import seller_rating_summary
from apps.orders.services import CouponError, apply_coupon, checkout
from apps.orders.test_reviews import make_order
from apps.panel import reports
from apps.panel.models import AuditLog

SHIPPING = {"recipient_name": "علی رضایی", "phone": "09120000000", "city": "تهران", "address": "خیابان ولیعصر، پلاک ۱۰"}


class PanelBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.brand = Brand.objects.create(name="Apple", slug="apple", group="apple")
        cls.seller = make_user("09120005001")
        cls.buyer = make_user("09120005002", User.Role.BUYER)
        cls.staff = User.objects.create_user(phone="09120005003", password="x-pass-12345", is_staff=True)
        cls.admin = User.objects.create_superuser(phone="09120005004", password="x-pass-12345")

    def setUp(self):
        cache.clear()

    def grant(self, user, *codenames):
        for codename in codenames:
            perm = Permission.objects.get(codename=codename, content_type__app_label="panel")
            user.user_permissions.add(perm)
        user = User.objects.get(pk=user.pk)
        return user

    def login_staff(self):
        self.client.force_login(self.staff)

    def listing(self, slug, status=Listing.Status.PUBLISHED, **extra):
        return make_listing(self.seller, self.brand, slug, status, **extra)


class PermissionTests(PanelBase):
    URLS = [
        "panel:dashboard", "panel:products", "panel:product_create", "panel:inventory", "panel:orders",
        "panel:users", "panel:shops", "panel:payments", "panel:coupons", "panel:coupon_create", "panel:reviews",
        "panel:banners", "panel:banner_create", "panel:texts", "panel:reports", "panel:audit",
    ]  # fmt: skip

    def test_anonymous_is_sent_to_login(self):
        for name in self.URLS:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn(reverse("accounts:login"), response["Location"])

    def test_regular_user_gets_404(self):
        for user in (self.seller, self.buyer):
            self.client.force_login(user)
            for name in self.URLS:
                self.assertEqual(self.client.get(reverse(name)).status_code, 404, name)

    def test_inactive_staff_gets_404(self):
        inactive = User.objects.create_user(phone="09120005009", password="x-pass-12345", is_staff=True, is_active=False)
        # An inactive account cannot even log in, so the session never authenticates.
        self.client.force_login(inactive)
        self.assertIn(self.client.get(reverse("panel:dashboard")).status_code, (302, 404))

    def test_every_page_renders_for_staff(self):
        listing = self.listing("p-render")
        order = make_order(self.buyer, [listing])
        Payment.objects.create(order=order, gateway="sandbox", authority="AUTH-RENDER", amount=order.total)
        SellerReview.objects.create(order=order, seller=self.seller, buyer=self.buyer, rating=4, comment="خوب")
        Coupon.objects.create(code="RENDER10", kind=Coupon.Kind.PERCENT, value=10)
        self.login_staff()
        pages = [reverse(name) for name in self.URLS]
        pages += [
            reverse("panel:product_edit", args=[listing.pk]),
            reverse("panel:order_detail", args=[order.number]),
            reverse("panel:user_detail", args=[self.buyer.pk]),
            reverse("panel:payment_detail", args=[order.payments.get().pk]),
            reverse("panel:reports") + "?kind=daily&year=1405&month=1",
            reverse("panel:reports") + "?kind=yearly&year=1405",
            reverse("panel:inventory") + "?stock=available&q=iphone",
        ]
        for url in pages:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
            self.assertEqual(response["X-Robots-Tag"], "noindex, nofollow")
            self.assertIn("no-store", response["Cache-Control"])

    def test_mutations_reject_get(self):
        self.login_staff()
        listing = self.listing("p-get")
        self.assertEqual(self.client.get(reverse("panel:product_delete", args=[listing.pk])).status_code, 405)
        self.assertEqual(self.client.get(reverse("panel:product_action", args=[listing.pk])).status_code, 405)

    def test_csrf_is_enforced(self):
        from django.test import Client

        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.staff)
        listing = self.listing("p-csrf")
        response = strict.post(reverse("panel:product_delete", args=[listing.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Listing.objects.filter(pk=listing.pk).exists())

    def test_header_shows_panel_link_only_for_staff(self):
        self.client.force_login(self.buyer)
        self.assertNotContains(self.client.get(reverse("core:home")), reverse("panel:dashboard"))
        self.login_staff()
        self.assertContains(self.client.get(reverse("core:home")), reverse("panel:dashboard"))


class ProductTests(PanelBase):
    def form_data(self, **extra):
        data = {
            "seller_phone": self.seller.phone,
            "brand": self.brand.pk,
            "category": Listing.Category.PHONE,
            "model_name": "iPhone 14",
            "model_name_en": "iPhone 14",
            "storage_gb": "128",
            "ram_gb": "6",
            "color": "مشکی",
            "color_hex": "",
            "condition": Listing.Condition.GOOD,
            "battery_health": "90",
            "repair_status": Listing.RepairStatus.ORIGINAL,
            "registry_status": Listing.RegistryStatus.REGISTERED,
            "accessories": "",
            "price": "30000000",
            "city": "تهران",
            "description": "گوشی سالم با تمام لوازم و جعبه اصلی دستگاه",
            "status": Listing.Status.PUBLISHED,
        }
        data.update(extra)
        return data

    def test_create_listing(self):
        self.login_staff()
        response = self.client.post(reverse("panel:product_create"), self.form_data())
        listing = Listing.objects.get(model_name="iPhone 14")
        self.assertRedirects(response, reverse("panel:product_edit", args=[listing.pk]))
        self.assertEqual(listing.seller, self.seller)
        self.assertEqual(listing.status, Listing.Status.PUBLISHED)
        self.assertIsNotNone(listing.published_at)
        self.assertEqual(listing.color_hex, "#1c1c1e")
        self.assertTrue(AuditLog.objects.filter(action="product.create", actor=self.staff).exists())

    def test_create_rejects_unknown_or_non_seller(self):
        self.login_staff()
        for phone in ("09129999999", self.buyer.phone):
            response = self.client.post(reverse("panel:product_create"), self.form_data(seller_phone=phone))
            self.assertEqual(response.status_code, 200)
            self.assertFalse(Listing.objects.filter(model_name="iPhone 14").exists())

    def test_create_rejects_bad_price_and_featured_draft(self):
        self.login_staff()
        self.client.post(reverse("panel:product_create"), self.form_data(price="5"))
        self.client.post(
            reverse("panel:product_create"), self.form_data(status=Listing.Status.DRAFT, is_featured="on")
        )
        self.assertFalse(Listing.objects.exists())

    def test_edit_changes_price_and_logs(self):
        listing = self.listing("p-edit")
        self.login_staff()
        data = self.form_data(model_name="iPhone 13", price="26000000")
        response = self.client.post(reverse("panel:product_edit", args=[listing.pk]), data)
        self.assertRedirects(response, reverse("panel:product_edit", args=[listing.pk]))
        listing.refresh_from_db()
        self.assertEqual(listing.price, 26_000_000)
        self.assertTrue(AuditLog.objects.filter(action="product.update").exists())

    def test_approve_reject_and_feature(self):
        pending = self.listing("p-pending", Listing.Status.PENDING)
        self.login_staff()
        self.client.post(reverse("panel:product_action", args=[pending.pk]), {"action": "approve"})
        pending.refresh_from_db()
        self.assertEqual(pending.status, Listing.Status.PUBLISHED)
        self.assertIsNotNone(pending.published_at)
        self.client.post(reverse("panel:product_action", args=[pending.pk]), {"action": "feature"})
        pending.refresh_from_db()
        self.assertTrue(pending.is_featured)
        self.client.post(reverse("panel:product_action", args=[pending.pk]), {"action": "hide"})
        pending.refresh_from_db()
        self.assertEqual(pending.status, Listing.Status.DRAFT)

    def test_invalid_action_is_rejected(self):
        listing = self.listing("p-bad-action")
        self.login_staff()
        self.client.post(reverse("panel:product_action", args=[listing.pk]), {"action": "explode"})
        listing.refresh_from_db()
        self.assertEqual(listing.status, Listing.Status.PUBLISHED)

    def test_delete_listing(self):
        listing = self.listing("p-delete")
        self.login_staff()
        self.client.post(reverse("panel:product_delete", args=[listing.pk]))
        self.assertFalse(Listing.objects.filter(pk=listing.pk).exists())
        self.assertTrue(AuditLog.objects.filter(action="product.delete").exists())

    def test_delete_blocked_while_order_is_pending_payment(self):
        listing = self.listing("p-reserved")
        make_order(self.buyer, [listing], status=Order.Status.PENDING_PAYMENT)
        self.login_staff()
        self.client.post(reverse("panel:product_delete", args=[listing.pk]))
        self.assertTrue(Listing.objects.filter(pk=listing.pk).exists())

    def test_cannot_unpublish_reserved_listing(self):
        listing = self.listing("p-reserved-hide")
        make_order(self.buyer, [listing], status=Order.Status.PENDING_PAYMENT)
        self.login_staff()
        self.client.post(reverse("panel:product_action", args=[listing.pk]), {"action": "hide"})
        listing.refresh_from_db()
        self.assertEqual(listing.status, Listing.Status.PUBLISHED)

    def test_delete_keeps_order_history(self):
        listing = self.listing("p-history", Listing.Status.SOLD)
        order = make_order(self.buyer, [listing])
        self.login_staff()
        self.client.post(reverse("panel:product_delete", args=[listing.pk]))
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())
        self.assertEqual(order.items.count(), 1)


class InventoryTests(PanelBase):
    def test_update_price_and_status(self):
        listing = self.listing("inv-one")
        self.login_staff()
        response = self.client.post(
            reverse("panel:inventory_update", args=[listing.pk]), {"price": "27500000", "status": "draft"}
        )
        self.assertEqual(response.status_code, 302)
        listing.refresh_from_db()
        self.assertEqual((listing.price, listing.status), (27_500_000, Listing.Status.DRAFT))

    def test_update_rejects_tiny_price(self):
        listing = self.listing("inv-low")
        self.login_staff()
        self.client.post(reverse("panel:inventory_update", args=[listing.pk]), {"price": "10", "status": "published"})
        listing.refresh_from_db()
        self.assertEqual(listing.price, 25_000_000)

    def test_reserved_listing_cannot_be_hidden(self):
        listing = self.listing("inv-reserved")
        make_order(self.buyer, [listing], status=Order.Status.PENDING_PAYMENT)
        self.login_staff()
        self.client.post(reverse("panel:inventory_update", args=[listing.pk]), {"price": "25000000", "status": "draft"})
        listing.refresh_from_db()
        self.assertEqual(listing.status, Listing.Status.PUBLISHED)

    def test_bulk_percent_price_change(self):
        first, second = self.listing("inv-b1"), self.listing("inv-b2")
        self.login_staff()
        self.client.post(
            reverse("panel:inventory_bulk"),
            {"ids": [first.pk, second.pk], "action": "price_percent", "amount": "-10"},
        )
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((first.price, second.price), (22_500_000, 22_500_000))

    def test_bulk_skips_price_out_of_range_and_reserved(self):
        cheap = self.listing("inv-cheap", price=150_000)
        reserved = self.listing("inv-res")
        make_order(self.buyer, [reserved], status=Order.Status.PENDING_PAYMENT)
        self.login_staff()
        self.client.post(reverse("panel:inventory_bulk"), {"ids": [cheap.pk], "action": "price_percent", "amount": "-50"})
        cheap.refresh_from_db()
        self.assertEqual(cheap.price, 150_000)
        self.client.post(reverse("panel:inventory_bulk"), {"ids": [reserved.pk], "action": "hide"})
        reserved.refresh_from_db()
        self.assertEqual(reserved.status, Listing.Status.PUBLISHED)

    def test_bulk_ignores_ids_outside_inventory(self):
        pending = self.listing("inv-pending", Listing.Status.PENDING)
        self.login_staff()
        self.client.post(reverse("panel:inventory_bulk"), {"ids": [pending.pk], "action": "publish"})
        pending.refresh_from_db()
        self.assertEqual(pending.status, Listing.Status.PENDING)

    def test_bulk_requires_amount_for_price_actions(self):
        listing = self.listing("inv-amount")
        self.login_staff()
        self.client.post(reverse("panel:inventory_bulk"), {"ids": [listing.pk], "action": "price_fixed"})
        listing.refresh_from_db()
        self.assertEqual(listing.price, 25_000_000)


class OrderTests(PanelBase):
    def test_shipping_flow_records_history(self):
        order = make_order(self.buyer, [self.listing("o-ship", Listing.Status.SOLD)])
        self.login_staff()
        url = reverse("panel:order_action", args=[order.number])
        self.client.post(url, {"action": "shipping", "shipping_status": "processing"})
        self.client.post(url, {"action": "shipping", "shipping_status": "shipped", "tracking_code": "RR123456789IR"})
        order.refresh_from_db()
        self.assertEqual(order.shipping_status, Order.ShippingStatus.SHIPPED)
        self.assertEqual(order.tracking_code, "RR123456789IR")
        self.assertIsNotNone(order.shipped_at)
        self.client.post(url, {"action": "shipping", "shipping_status": "delivered", "tracking_code": "RR123456789IR"})
        order.refresh_from_db()
        self.assertIsNotNone(order.delivered_at)
        self.assertEqual(ShippingEvent.objects.filter(order=order).count(), 3)

    def test_buyer_sees_tracking_code(self):
        order = make_order(self.buyer, [self.listing("o-track", Listing.Status.SOLD)])
        self.login_staff()
        self.client.post(
            reverse("panel:order_action", args=[order.number]),
            {"action": "shipping", "shipping_status": "shipped", "tracking_code": "TRK-777"},
        )
        self.client.force_login(self.buyer)
        self.assertContains(self.client.get(order.get_absolute_url()), "TRK-777")

    def test_shipping_rejects_bad_tracking_and_unpaid(self):
        paid = make_order(self.buyer, [self.listing("o-bad", Listing.Status.SOLD)])
        pending = make_order(self.buyer, [self.listing("o-pend")], status=Order.Status.PENDING_PAYMENT)
        self.login_staff()
        self.client.post(
            reverse("panel:order_action", args=[paid.number]),
            {"action": "shipping", "shipping_status": "shipped", "tracking_code": "<script>"},
        )
        self.client.post(
            reverse("panel:order_action", args=[pending.number]), {"action": "shipping", "shipping_status": "shipped"}
        )
        paid.refresh_from_db()
        pending.refresh_from_db()
        self.assertEqual(paid.shipping_status, Order.ShippingStatus.PENDING)
        self.assertEqual(pending.shipping_status, Order.ShippingStatus.PENDING)
        self.assertFalse(ShippingEvent.objects.exists())

    def test_cancel_pending_order_releases_listing(self):
        listing = self.listing("o-cancel")
        order = make_order(self.buyer, [listing], status=Order.Status.PENDING_PAYMENT)
        self.login_staff()
        self.client.post(reverse("panel:order_action", args=[order.number]), {"action": "cancel"})
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELED)
        from apps.orders.services import cart_listing_problems

        self.assertEqual(cart_listing_problems(self.buyer, [listing.pk]), set())

    def test_cannot_cancel_paid_order(self):
        order = make_order(self.buyer, [self.listing("o-nocancel", Listing.Status.SOLD)])
        self.login_staff()
        self.client.post(reverse("panel:order_action", args=[order.number]), {"action": "cancel"})
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)

    def test_refund_and_relist(self):
        listing = self.listing("o-refund", Listing.Status.SOLD)
        order = make_order(self.buyer, [listing])
        self.grant(self.staff, "refund_orders")
        self.login_staff()
        self.client.post(reverse("panel:order_action", args=[order.number]), {"action": "refund", "relist": "1"})
        order.refresh_from_db()
        listing.refresh_from_db()
        self.assertEqual(order.status, Order.Status.REFUNDED)
        self.assertEqual(listing.status, Listing.Status.PUBLISHED)

    def test_refund_without_relist_keeps_listing_sold(self):
        listing = self.listing("o-refund2", Listing.Status.SOLD)
        order = make_order(self.buyer, [listing])
        self.grant(self.staff, "refund_orders")
        self.login_staff()
        self.client.post(reverse("panel:order_action", args=[order.number]), {"action": "refund"})
        listing.refresh_from_db()
        self.assertEqual(listing.status, Listing.Status.SOLD)

    def test_note_is_saved_and_hidden_from_buyer(self):
        order = make_order(self.buyer, [self.listing("o-note", Listing.Status.SOLD)])
        self.login_staff()
        self.client.post(reverse("panel:order_action", args=[order.number]), {"action": "note", "admin_note": "رمز-داخلی-۱۲۳"})
        order.refresh_from_db()
        self.assertEqual(order.admin_note, "رمز-داخلی-۱۲۳")
        self.client.force_login(self.buyer)
        self.assertNotContains(self.client.get(order.get_absolute_url()), "رمز-داخلی")

    def test_order_filters(self):
        make_order(self.buyer, [self.listing("o-f1", Listing.Status.SOLD)])
        make_order(self.buyer, [self.listing("o-f2")], status=Order.Status.PENDING_PAYMENT)
        self.login_staff()
        response = self.client.get(reverse("panel:orders"), {"status": "paid"})
        self.assertEqual(len(response.context["page"].object_list), 1)
        response = self.client.get(reverse("panel:orders"), {"status": "not-a-status"})
        self.assertEqual(response.status_code, 200)


class UserTests(PanelBase):
    def test_deactivate_and_reactivate_user(self):
        self.grant(self.staff, "manage_users")
        self.login_staff()
        url = reverse("panel:user_action", args=[self.buyer.pk])
        self.client.post(url, {"action": "toggle_active"})
        self.buyer.refresh_from_db()
        self.assertFalse(self.buyer.is_active)
        self.client.post(url, {"action": "toggle_active"})
        self.buyer.refresh_from_db()
        self.assertTrue(self.buyer.is_active)

    def test_deactivated_seller_listings_disappear(self):
        listing = self.listing("u-hide")
        self.assertTrue(Listing.objects.public().filter(pk=listing.pk).exists())
        self.grant(self.staff, "manage_users")
        self.login_staff()
        self.client.post(reverse("panel:user_action", args=[self.seller.pk]), {"action": "toggle_active"})
        self.assertFalse(Listing.objects.public().filter(pk=listing.pk).exists())

    def test_staff_cannot_change_self_superuser_or_other_staff(self):
        self.grant(self.staff, "manage_users")
        self.login_staff()
        for target in (self.staff, self.admin):
            self.client.post(reverse("panel:user_action", args=[target.pk]), {"action": "toggle_active"})
            target.refresh_from_db()
            self.assertTrue(target.is_active)
        other_staff = User.objects.create_user(phone="09120005010", password="x-pass-12345", is_staff=True)
        self.client.post(reverse("panel:user_action", args=[other_staff.pk]), {"action": "toggle_active"})
        other_staff.refresh_from_db()
        self.assertTrue(other_staff.is_active)

    def test_staff_cannot_grant_staff(self):
        self.grant(self.staff, "manage_users")
        self.login_staff()
        response = self.client.post(
            reverse("panel:user_action", args=[self.buyer.pk]), {"action": "toggle_staff"}
        )
        self.assertEqual(response.status_code, 403)
        self.buyer.refresh_from_db()
        self.assertFalse(self.buyer.is_staff)

    def test_superuser_can_grant_and_revoke_staff(self):
        self.client.force_login(self.admin)
        url = reverse("panel:user_action", args=[self.buyer.pk])
        self.client.post(url, {"action": "toggle_staff"})
        self.buyer.refresh_from_db()
        self.assertTrue(self.buyer.is_staff)
        self.client.post(url, {"action": "toggle_staff"})
        self.buyer.refresh_from_db()
        self.assertFalse(self.buyer.is_staff)

    def test_change_role_validates(self):
        self.grant(self.staff, "manage_users")
        self.login_staff()
        url = reverse("panel:user_action", args=[self.buyer.pk])
        self.client.post(url, {"action": "set_role", "role": "hacker"})
        self.buyer.refresh_from_db()
        self.assertEqual(self.buyer.role, User.Role.BUYER)
        self.client.post(url, {"action": "set_role", "role": User.Role.PERSONAL})
        self.buyer.refresh_from_db()
        self.assertEqual(self.buyer.role, User.Role.PERSONAL)

    def test_user_search(self):
        self.login_staff()
        response = self.client.get(reverse("panel:users"), {"q": "09120005002"})
        self.assertEqual([u.pk for u in response.context["page"].object_list], [self.buyer.pk])


class CouponTests(PanelBase):
    def coupon(self, **extra):
        values = {"code": "OFF10", "kind": Coupon.Kind.PERCENT, "value": 10}
        values.update(extra)
        return Coupon.objects.create(**values)

    def fill_cart(self, user, *listings):
        for listing in listings:
            CartItem.objects.create(user=user, listing=listing)

    def test_create_coupon_normalizes_code(self):
        self.login_staff()
        response = self.client.post(
            reverse("panel:coupon_create"),
            {"code": "  yalda۱۴۰۵ ", "title": "یلدا", "kind": "percent", "value": "15", "min_order_total": "0", "is_active": "on"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Coupon.objects.filter(code="YALDA1405").exists())

    def test_duplicate_code_is_rejected(self):
        self.coupon()
        self.login_staff()
        response = self.client.post(
            reverse("panel:coupon_create"), {"code": "off10", "kind": "percent", "value": "5", "min_order_total": "0"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Coupon.objects.count(), 1)

    def test_percent_over_100_is_rejected(self):
        self.login_staff()
        response = self.client.post(
            reverse("panel:coupon_create"), {"code": "BIG", "kind": "percent", "value": "150", "min_order_total": "0"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Coupon.objects.exists())

    def test_toggle_and_delete(self):
        coupon = self.coupon()
        self.login_staff()
        self.client.post(reverse("panel:coupon_toggle", args=[coupon.pk]))
        coupon.refresh_from_db()
        self.assertFalse(coupon.is_active)
        self.client.post(reverse("panel:coupon_delete", args=[coupon.pk]))
        self.assertFalse(Coupon.objects.exists())

    def test_percent_with_cap(self):
        self.coupon(value=50, max_discount=1_000_000)
        listing = self.listing("c-cap")
        coupon, discount = apply_coupon(self.buyer, "off10", listing.price)
        self.assertEqual(discount, 1_000_000)
        self.assertEqual(coupon.code, "OFF10")

    def test_checkout_applies_discount(self):
        self.coupon()
        listing = self.listing("c-checkout")
        self.fill_cart(self.buyer, listing)
        order = checkout(self.buyer, {**SHIPPING, "coupon_code": "off10"})
        self.assertEqual(order.discount_amount, 2_500_000)
        self.assertEqual(order.total, 22_500_000)
        self.assertEqual(order.subtotal, 25_000_000)
        self.assertEqual(order.coupon_code, "OFF10")

    def test_unknown_and_inactive_codes_give_same_error(self):
        self.coupon(code="DEAD", is_active=False)
        with self.assertRaises(CouponError) as unknown:
            apply_coupon(self.buyer, "NOPE", 25_000_000)
        with self.assertRaises(CouponError) as inactive:
            apply_coupon(self.buyer, "DEAD", 25_000_000)
        self.assertEqual(str(unknown.exception), str(inactive.exception))

    def test_date_window(self):
        now = timezone.now()
        self.coupon(code="FUTURE", starts_at=now + timedelta(days=1))
        self.coupon(code="PAST", ends_at=now - timedelta(days=1))
        for code in ("FUTURE", "PAST"):
            with self.assertRaises(CouponError):
                apply_coupon(self.buyer, code, 25_000_000)

    def test_minimum_total(self):
        self.coupon(min_order_total=50_000_000)
        with self.assertRaises(CouponError):
            apply_coupon(self.buyer, "OFF10", 25_000_000)

    def test_per_user_and_total_limits(self):
        self.coupon(per_user_limit=1, usage_limit=1)
        first, second = self.listing("c-l1"), self.listing("c-l2")
        self.fill_cart(self.buyer, first)
        checkout(self.buyer, {**SHIPPING, "coupon_code": "OFF10"})
        with self.assertRaises(CouponError):
            apply_coupon(self.buyer, "OFF10", second.price)
        other = make_user("09120005011", User.Role.BUYER)
        with self.assertRaises(CouponError):
            apply_coupon(other, "OFF10", second.price)

    def test_canceled_order_frees_coupon_use(self):
        self.coupon(per_user_limit=1)
        listing = self.listing("c-free")
        self.fill_cart(self.buyer, listing)
        order = checkout(self.buyer, {**SHIPPING, "coupon_code": "OFF10"})
        Order.objects.filter(pk=order.pk).update(status=Order.Status.CANCELED)
        coupon, _discount = apply_coupon(self.buyer, "OFF10", listing.price)
        self.assertEqual(coupon.code, "OFF10")

    def test_payable_never_drops_below_minimum(self):
        self.coupon(code="HUGE", kind=Coupon.Kind.FIXED, value=40_000_000)
        _coupon, discount = apply_coupon(self.buyer, "HUGE", 25_000_000)
        self.assertEqual(25_000_000 - discount, 1000)

    def test_failed_attempts_are_throttled(self):
        self.coupon()
        for _ in range(10):
            with self.assertRaises(CouponError):
                apply_coupon(self.buyer, "GUESS", 25_000_000)
        with self.assertRaises(CouponError) as ctx:
            apply_coupon(self.buyer, "OFF10", 25_000_000)
        self.assertIn("تلاش", str(ctx.exception))

    def test_checkout_form_shows_coupon_error(self):
        # Coupons are entered in the cart; a saved code that is invalid by
        # checkout time must block the order with the generic coupon message.
        listing = self.listing("c-form")
        self.fill_cart(self.buyer, listing)
        self.client.force_login(self.buyer)
        session = self.client.session
        session["cart_coupon_code"] = "WRONG"
        session.save()
        response = self.client.post(reverse("orders:checkout"), SHIPPING)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "کد تخفیف معتبر نیست")
        self.assertFalse(Order.objects.exists())


class ReviewModerationTests(PanelBase):
    def test_hidden_review_leaves_public_rating(self):
        order = make_order(self.buyer, [self.listing("r-one", Listing.Status.SOLD)])
        review = SellerReview.objects.create(order=order, seller=self.seller, buyer=self.buyer, rating=1, comment="بد")
        self.assertEqual(seller_rating_summary(self.seller)["count"], 1)
        self.login_staff()
        self.client.post(reverse("panel:review_action", args=[review.pk]), {"action": "hide"})
        review.refresh_from_db()
        self.assertFalse(review.is_visible)
        self.assertEqual(seller_rating_summary(self.seller)["count"], 0)
        self.client.post(reverse("panel:review_action", args=[review.pk]), {"action": "show"})
        self.assertEqual(seller_rating_summary(self.seller)["count"], 1)

    def test_delete_review(self):
        order = make_order(self.buyer, [self.listing("r-del", Listing.Status.SOLD)])
        review = SellerReview.objects.create(order=order, seller=self.seller, buyer=self.buyer, rating=3)
        self.login_staff()
        self.client.post(reverse("panel:review_action", args=[review.pk]), {"action": "delete"})
        self.assertFalse(SellerReview.objects.exists())


class ContentTests(PanelBase):
    def png(self, name="banner.png"):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        buffer = io.BytesIO()
        Image.new("RGB", (1200, 400), (30, 90, 120)).save(buffer, "PNG")
        return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")

    def banner_data(self, **extra):
        data = {
            "title": "حراج زمستانی",
            "kicker": "",
            "cta_text": "مشاهده",
            "link_url": "/phones/",
            "image": self.png(),
            "placement": Banner.Placement.HOME,
            "sort_order": "1",
            "is_active": "on",
        }
        data.update(extra)
        return data

    def test_banner_create_and_show_on_home(self):
        self.login_staff()
        response = self.client.post(reverse("panel:banner_create"), self.banner_data())
        self.assertEqual(response.status_code, 302)
        banner = Banner.objects.get()
        self.assertContains(self.client.get(reverse("core:home")), "حراج زمستانی")
        banner.image.delete(save=False)

    def test_banner_rejects_dangerous_links(self):
        self.login_staff()
        for link in ("javascript:alert(1)", "//evil.example/x", "http://insecure.example", "data:text/html,x"):
            response = self.client.post(reverse("panel:banner_create"), self.banner_data(link_url=link, image=self.png()))
            self.assertEqual(response.status_code, 200, link)
        self.assertFalse(Banner.objects.exists())

    def test_banner_rejects_non_image(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.login_staff()
        fake = SimpleUploadedFile("evil.png", b"<script>alert(1)</script>", content_type="image/png")
        response = self.client.post(reverse("panel:banner_create"), self.banner_data(image=fake))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Banner.objects.exists())

    def test_scheduled_banner_not_live_outside_window(self):
        banner = Banner.objects.create(
            title="آینده", link_url="/", image="banners/x.png", starts_at=timezone.now() + timedelta(days=2)
        )
        self.assertFalse(banner.is_live)
        self.assertNotIn(banner, Banner.objects.live(Banner.Placement.HOME))

    def test_site_text_override_and_reset(self):
        self.login_staff()
        data = {key: "" for key in __import__("apps.content.texts", fromlist=["SITE_TEXTS"]).SITE_TEXTS}
        data["site_announcement"] = "اطلاعیه <b>تست</b>"
        self.client.post(reverse("panel:texts"), data)
        self.assertEqual(SiteText.objects.get(key="site_announcement").value, "اطلاعیه <b>تست</b>")
        page = self.client.get(reverse("core:home"))
        self.assertContains(page, "اطلاعیه &lt;b&gt;تست&lt;/b&gt;")
        data["site_announcement"] = ""
        self.client.post(reverse("panel:texts"), data)
        self.assertFalse(SiteText.objects.filter(key="site_announcement").exists())
        self.assertEqual(get_text("site_announcement"), "")


class ReportTests(PanelBase):
    def paid_order(self, slug, when, discount=0):
        order = make_order(self.buyer, [self.listing(slug, Listing.Status.SOLD)])
        order.paid_at = when
        order.discount_amount = discount
        order.total = order.total - discount
        order.save()
        return order

    def test_daily_monthly_yearly_bucketing(self):
        now = timezone.now()
        self.paid_order("rp-1", now)
        self.paid_order("rp-2", now, discount=1_000_000)
        jalali = reports.to_jalali(now)
        daily = reports.build_report("daily", jalali.year, jalali.month)
        monthly = reports.build_report("monthly", jalali.year)
        yearly = reports.build_report("yearly", jalali.year)
        for report in (daily, monthly, yearly):
            self.assertEqual(report.totals.orders, 2)
            self.assertEqual(report.totals.net, 49_000_000)
            self.assertEqual(report.totals.discount, 1_000_000)
            self.assertEqual(report.totals.gross, 50_000_000)
        self.assertEqual(daily.rows[jalali.day - 1].orders, 2)
        self.assertEqual(monthly.rows[jalali.month - 1].orders, 2)
        self.assertEqual(len(yearly.rows), reports.YEARLY_SPAN)

    def test_unpaid_and_refunded_do_not_count_as_revenue(self):
        now = timezone.now()
        pending = make_order(self.buyer, [self.listing("rp-pend")], status=Order.Status.PENDING_PAYMENT)
        refunded = self.paid_order("rp-ref", now)
        Order.objects.filter(pk=refunded.pk).update(status=Order.Status.REFUNDED)
        jalali = reports.to_jalali(now)
        report = reports.build_report("monthly", jalali.year)
        self.assertEqual(report.totals.net, 0)
        self.assertEqual(report.totals.refunded, 25_000_000)
        self.assertEqual(pending.status, Order.Status.PENDING_PAYMENT)

    def test_orders_outside_period_are_excluded(self):
        self.paid_order("rp-old", timezone.now() - timedelta(days=800))
        jalali = reports.to_jalali(timezone.now())
        self.assertEqual(reports.build_report("monthly", jalali.year).totals.orders, 0)

    def test_days_in_month(self):
        self.assertEqual(reports.days_in_month(1405, 1), 31)
        self.assertEqual(reports.days_in_month(1405, 7), 30)
        self.assertEqual(reports.days_in_month(1405, 12), 29)
        self.assertEqual(reports.days_in_month(1403, 12), 30)  # leap year

    def test_csv_export(self):
        now = timezone.now()
        self.paid_order("rp-csv", now)
        jalali = reports.to_jalali(now)
        self.grant(self.staff, "export_reports")
        self.login_staff()
        response = self.client.get(reverse("panel:report_export"), {"kind": "monthly", "year": jalali.year})
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
        self.assertEqual(rows[-1][0], "جمع کل")
        self.assertEqual(rows[-1][5], "25000000")

    def test_excel_export(self):
        now = timezone.now()
        self.paid_order("rp-xlsx", now, discount=1_000_000)
        jalali = reports.to_jalali(now)
        self.grant(self.staff, "export_reports")
        self.login_staff()
        response = self.client.get(reverse("panel:report_export_excel"), {"kind": "monthly", "year": jalali.year})
        self.assertEqual(response.status_code, 200)
        self.assertIn("spreadsheetml", response["Content-Type"])
        self.assertIn(".xlsx", response["Content-Disposition"])
        self.assertEqual(response.content[:2], b"PK")  # xlsx is a zip archive

        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(response.content))
        ws = wb.active
        self.assertTrue(ws.sheet_view.rightToLeft)
        self.assertIn("فروش ماهانه", ws["A1"].value)
        values = [cell.value for row in ws.iter_rows() for cell in row]
        self.assertIn("جمع کل", values)
        self.assertIn(24_000_000, values)  # net after the 1,000,000 discount
        self.assertIn(25_000_000, values)  # gross

    def test_invalid_report_input_falls_back(self):
        self.grant(self.staff, "export_reports")
        self.login_staff()
        for query in ("kind=weird&year=1405", "kind=daily&year=abc", "kind=daily&year=1405&month=13", "kind=yearly&year=99999"):
            self.assertEqual(self.client.get(f"{reverse('panel:reports')}?{query}").status_code, 200, query)
        response = self.client.get(reverse("panel:report_export"), {"kind": "weird", "year": "1405"})
        self.assertEqual(response.status_code, 200)


class DashboardAndAuditTests(PanelBase):
    def test_dashboard_numbers(self):
        listing = self.listing("d-one", Listing.Status.SOLD)
        make_order(self.buyer, [listing])
        self.login_staff()
        response = self.client.get(reverse("panel:dashboard"))
        self.assertContains(response, "۲۵,۰۰۰,۰۰۰")
        self.assertContains(response, self.seller.phone)

    def test_dashboard_extended_sections_use_real_data(self):
        listing = self.listing("d-ext", Listing.Status.SOLD)
        make_order(self.buyer, [listing])
        AuditLog.objects.create(actor=self.staff, actor_label=self.staff.phone, action="product.create", summary="تست فعالیت")
        self.login_staff()
        context = self.client.get(reverse("panel:dashboard")).context
        pipeline = {row["label"]: row["count"] for row in context["order_pipeline"]}
        self.assertEqual(pipeline["پرداخت‌شده"], 1)
        self.assertEqual(pipeline["آماده ارسال"], 1)
        inventory = {row["label"]: row["count"] for row in context["inventory_summary"]}
        self.assertEqual(inventory["فروخته‌شده"], 1)
        self.assertEqual(context["finance"]["net"], 25_000_000)
        self.assertEqual(context["finance"]["aov"], 25_000_000)
        self.assertEqual(context["top_models"][0]["count"], 1)
        self.assertEqual(context["recent_activities"][0]["label"], "ساخت محصول")
        self.assertEqual(len(context["monthly_rows"]), 12)

    def test_dashboard_reference_features_data(self):
        listing = self.listing("d-feat", Listing.Status.SOLD)
        make_order(self.buyer, [listing])
        AuditLog.objects.create(actor=self.staff, actor_label=self.staff.phone, action="order.shipping", summary="تست")
        self.login_staff()
        context = self.client.get(reverse("panel:dashboard")).context
        # KPI deltas exist (None is allowed when the previous period has no baseline).
        for entry in context["sales"]:
            self.assertIn("delta_pct", entry)
            self.assertIn("delta_label", entry)
        self.assertTrue(context["today_label"])
        # Weekly chart + y-axis ticks for all three chart ranges.
        self.assertEqual(len(context["weekly_rows"]), 8)
        self.assertEqual(context["weekly_rows"][-1]["orders"], 1)
        for key in ("daily_ticks", "monthly_ticks", "weekly_ticks"):
            self.assertEqual(len(context[key]), 5)
            self.assertEqual(context[key][0], "۲۵ میلیون")  # compact label for the 25,000,000 max
        # Top models carry a (possibly empty) representative image; activities carry an icon.
        self.assertIn("image_url", context["top_models"][0])
        self.assertEqual(context["recent_activities"][0]["icon"], "cart")

    def test_audit_log_is_append_only_in_admin(self):
        from django.contrib import admin

        model_admin = admin.site._registry[AuditLog]
        self.assertFalse(model_admin.has_add_permission(None))
        self.assertFalse(model_admin.has_change_permission(None))
        self.assertFalse(model_admin.has_delete_permission(None))

    def test_audit_records_actor_and_ip(self):
        listing = self.listing("a-one")
        self.login_staff()
        self.client.post(reverse("panel:product_delete", args=[listing.pk]), REMOTE_ADDR="203.0.113.7")
        entry = AuditLog.objects.get(action="product.delete")
        self.assertEqual(entry.actor, self.staff)
        self.assertEqual(entry.ip_address, "203.0.113.7")

    def test_next_redirect_is_validated(self):
        listing = self.listing("a-next")
        self.login_staff()
        response = self.client.post(
            reverse("panel:product_action", args=[listing.pk]), {"action": "reject", "next": "https://evil.example/"}
        )
        self.assertEqual(response["Location"], reverse("panel:products"))
        response = self.client.post(
            reverse("panel:product_action", args=[listing.pk]), {"action": "approve", "next": "/panel/inventory/"}
        )
        self.assertEqual(response["Location"], "/panel/inventory/")


class PaymentPanelTests(PanelBase):
    def test_payment_list_search_and_detail(self):
        order = make_order(self.buyer, [self.listing("pm-one", Listing.Status.SOLD)])
        payment = Payment.objects.create(
            order=order, gateway="sandbox", authority="SBX-FIND-ME", amount=order.total, status=Payment.Status.SUCCEEDED
        )
        self.login_staff()
        response = self.client.get(reverse("panel:payments"), {"q": "FIND-ME"})
        self.assertEqual([p.pk for p in response.context["page"].object_list], [payment.pk])
        self.assertEqual(self.client.get(reverse("panel:payment_detail", args=[payment.pk])).status_code, 200)

    def test_verify_requires_post_and_skips_succeeded(self):
        order = make_order(self.buyer, [self.listing("pm-two", Listing.Status.SOLD)])
        payment = Payment.objects.create(
            order=order, gateway="sandbox", authority="SBX-DONE", amount=order.total, status=Payment.Status.SUCCEEDED
        )
        self.grant(self.staff, "reverify_payments")
        self.login_staff()
        url = reverse("panel:payment_verify", args=[payment.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)


class SensitiveRbacTests(PanelBase):
    def test_staff_without_refund_permission_is_denied(self):
        listing = self.listing("rbac-ref", Listing.Status.SOLD)
        order = make_order(self.buyer, [listing])
        self.login_staff()
        response = self.client.post(
            reverse("panel:order_action", args=[order.number]),
            {"action": "refund"},
        )
        self.assertEqual(response.status_code, 403)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)

    def test_staff_without_export_permission_is_denied(self):
        self.login_staff()
        for name in ("panel:report_export", "panel:report_export_excel"):
            response = self.client.get(reverse(name), {"kind": "monthly", "year": 1405})
            self.assertEqual(response.status_code, 403, name)

    def test_staff_without_reverify_permission_is_denied(self):
        order = make_order(self.buyer, [self.listing("rbac-pay", Listing.Status.SOLD)])
        payment = Payment.objects.create(
            order=order, gateway="sandbox", authority="SBX-RBAC", amount=order.total, status=Payment.Status.PENDING
        )
        self.login_staff()
        response = self.client.post(reverse("panel:payment_verify", args=[payment.pk]))
        self.assertEqual(response.status_code, 403)

    def test_staff_without_manage_users_cannot_change_roles(self):
        self.login_staff()
        response = self.client.post(
            reverse("panel:user_action", args=[self.buyer.pk]),
            {"action": "set_role", "role": User.Role.PERSONAL},
        )
        self.assertEqual(response.status_code, 403)
        self.buyer.refresh_from_db()
        self.assertEqual(self.buyer.role, User.Role.BUYER)

    def test_staff_cannot_escalate_own_account(self):
        self.login_staff()
        response = self.client.post(
            reverse("panel:user_action", args=[self.staff.pk]),
            {"action": "toggle_staff"},
        )
        # Self-edit is blocked before capability checks; no privilege change.
        self.assertEqual(response.status_code, 302)
        self.staff.refresh_from_db()
        self.assertFalse(self.staff.has_perm("panel.refund_orders"))
        self.assertFalse(self.staff.is_superuser)

    def test_authorized_refund_writes_audit_log(self):
        listing = self.listing("rbac-aud", Listing.Status.SOLD)
        order = make_order(self.buyer, [listing])
        self.grant(self.staff, "refund_orders")
        self.login_staff()
        self.client.post(reverse("panel:order_action", args=[order.number]), {"action": "refund"})
        self.assertTrue(
            AuditLog.objects.filter(actor=self.staff, action="order.refund", target_id=str(order.pk)).exists()
        )
