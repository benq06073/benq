from datetime import timedelta
from unittest import mock
from urllib.parse import urlencode

from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Brand, Listing
from apps.catalog.test_dashboard import make_listing, make_user
from apps.orders.models import CartItem, Coupon, Order, OrderItem, Payment
from apps.orders.payments import GatewayVerification, PaymentError, ZarinPalGateway
from apps.orders.services import release_stale_orders

SHIPPING = {
    "recipient_name": "علی رضایی",
    "phone": "۰۹۱۲۱۲۳۴۵۶۷",
    "city": "تهران",
    "address": "خیابان ولیعصر، پلاک ۱۰، واحد ۲",
}


class OrderFlowMixin:
    @classmethod
    def build_fixture(cls):
        cls.brand = Brand.objects.create(name="Apple", slug="apple", group="apple")
        cls.seller = make_user("09122220001")
        cls.buyer = make_user("09122220002", role=User.Role.BUYER)
        cls.other_buyer = make_user("09122220003", role=User.Role.BUYER)
        cls.listing = make_listing(cls.seller, cls.brand, "iphone-14", Listing.Status.PUBLISHED, price=40_000_000)

    def add_to_cart(self, user, listing=None):
        self.client.force_login(user)
        return self.client.post(reverse("orders:cart_add", args=[(listing or self.listing).slug]))

    def checkout(self, user):
        self.client.force_login(user)
        return self.client.post(reverse("orders:checkout"), SHIPPING)

    def last_order(self, user):
        return Order.objects.filter(buyer=user).order_by("-id").first()

    def pay(self, user, order, ok=True):
        payment = order.payments.order_by("-id").first()
        self.client.force_login(user)
        response = self.client.post(
            reverse("orders:sandbox_pay", args=[payment.authority]),
            {"action": "ok" if ok else "nok"},
        )
        self.assertEqual(response.status_code, 302)
        return self.client.get(response["Location"], follow=True)


class CartTests(OrderFlowMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_fixture()

    def test_cart_requires_login(self):
        response = self.client.get(reverse("orders:cart"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_owner_cannot_add_own_listing(self):
        self.add_to_cart(self.seller)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_adding_same_listing_twice_keeps_one_item(self):
        self.add_to_cart(self.buyer)
        self.add_to_cart(self.buyer)
        self.assertEqual(CartItem.objects.filter(user=self.buyer).count(), 1)

    def test_sold_listing_cannot_be_added(self):
        Listing.objects.filter(pk=self.listing.pk).update(status=Listing.Status.SOLD)
        response = self.add_to_cart(self.buyer)
        self.assertEqual(response.status_code, 404)

    def test_remove_only_own_cart_item(self):
        self.add_to_cart(self.buyer)
        item = CartItem.objects.get(user=self.buyer)
        self.client.force_login(self.other_buyer)
        self.client.post(reverse("orders:cart_remove", args=[item.pk]))
        self.assertEqual(CartItem.objects.count(), 1)
        self.client.force_login(self.buyer)
        self.client.post(reverse("orders:cart_remove", args=[item.pk]))
        self.assertEqual(CartItem.objects.count(), 0)


class CheckoutTests(OrderFlowMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_fixture()

    def test_checkout_creates_pending_order_and_redirects_to_gateway(self):
        self.add_to_cart(self.buyer)
        response = self.checkout(self.buyer)

        order = self.last_order(self.buyer)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/orders/payment/sandbox/"))
        self.assertEqual(order.status, Order.Status.PENDING_PAYMENT)
        self.assertEqual(order.total, 40_000_000)
        self.assertEqual(order.phone, "09121234567")
        item = OrderItem.objects.get(order=order)
        self.assertEqual(item.listing, self.listing)
        self.assertEqual(item.seller, self.seller)
        payment = Payment.objects.get(order=order)
        self.assertEqual(payment.status, Payment.Status.PENDING)
        self.assertEqual(payment.amount, 40_000_000)
        self.assertEqual(CartItem.objects.filter(user=self.buyer).count(), 0)

    def test_invalid_shipping_is_rejected(self):
        self.add_to_cart(self.buyer)
        self.client.force_login(self.buyer)
        response = self.client.post(reverse("orders:checkout"), {**SHIPPING, "phone": "123"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)

    def test_empty_cart_cannot_checkout(self):
        self.client.force_login(self.buyer)
        response = self.client.post(reverse("orders:checkout"), SHIPPING)
        self.assertRedirects(response, reverse("orders:cart"))
        self.assertEqual(Order.objects.count(), 0)

    def test_listing_reserved_by_pending_order_blocks_other_buyer(self):
        self.add_to_cart(self.other_buyer)
        self.add_to_cart(self.buyer)
        self.checkout(self.buyer)
        self.assertEqual(Order.objects.count(), 1)

        response = self.checkout(self.other_buyer)
        self.assertRedirects(response, reverse("orders:cart"))
        self.assertEqual(Order.objects.count(), 1)

    def test_listing_that_became_unavailable_blocks_checkout(self):
        self.add_to_cart(self.buyer)
        Listing.objects.filter(pk=self.listing.pk).update(status=Listing.Status.SOLD)
        response = self.checkout(self.buyer)
        self.assertRedirects(response, reverse("orders:cart"))
        self.assertEqual(Order.objects.count(), 0)

    def test_cart_shows_unavailable_items(self):
        self.add_to_cart(self.buyer)
        Listing.objects.filter(pk=self.listing.pk).update(status=Listing.Status.SOLD)
        self.client.force_login(self.buyer)
        response = self.client.get(reverse("orders:cart"))
        self.assertTrue(response.context["has_unavailable"])
        self.assertEqual(response.context["payable_count"], 0)


class CartCouponTests(OrderFlowMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_fixture()
        cls.coupon = Coupon.objects.create(code="OFF10", kind=Coupon.Kind.PERCENT, value=10)

    def setUp(self):
        self.add_to_cart(self.buyer)

    def apply_in_cart(self, code="off10"):
        self.client.force_login(self.buyer)
        return self.client.post(reverse("orders:cart_coupon_apply"), {"coupon_code": code})

    def cart_context(self):
        self.client.force_login(self.buyer)
        return self.client.get(reverse("orders:cart")).context

    def test_apply_valid_coupon_shows_discount_in_cart(self):
        response = self.apply_in_cart()
        self.assertRedirects(response, reverse("orders:cart"))
        context = self.cart_context()
        self.assertEqual(context["coupon_code"], "OFF10")
        self.assertEqual(context["discount_amount"], 4_000_000)
        self.assertEqual(context["final_total"], 36_000_000)
        self.assertEqual(self.client.session["cart_coupon_code"], "OFF10")

    def test_invalid_coupon_is_not_stored(self):
        self.apply_in_cart("NOPE404")
        self.assertNotIn("cart_coupon_code", self.client.session)
        context = self.cart_context()
        self.assertEqual(context["coupon_code"], "")
        self.assertEqual(context["discount_amount"], 0)
        self.assertEqual(context["final_total"], 40_000_000)

    def test_remove_coupon_clears_discount(self):
        self.apply_in_cart()
        self.client.force_login(self.buyer)
        self.client.post(reverse("orders:cart_coupon_remove"))
        self.assertNotIn("cart_coupon_code", self.client.session)
        context = self.cart_context()
        self.assertEqual(context["discount_amount"], 0)
        self.assertEqual(context["final_total"], 40_000_000)

    def test_apply_requires_payable_cart(self):
        self.client.force_login(self.other_buyer)
        self.client.post(reverse("orders:cart_coupon_apply"), {"coupon_code": "OFF10"})
        self.assertNotIn("cart_coupon_code", self.client.session)

    def test_saved_code_that_becomes_invalid_is_dropped(self):
        self.apply_in_cart()
        Coupon.objects.filter(pk=self.coupon.pk).update(is_active=False)
        context = self.cart_context()
        self.assertEqual(context["coupon_code"], "")
        self.assertTrue(context["coupon_notice"])
        self.assertNotIn("cart_coupon_code", self.client.session)

    def test_checkout_has_no_coupon_field_but_cart_discount_applies(self):
        self.apply_in_cart()
        self.client.force_login(self.buyer)
        page = self.client.get(reverse("orders:checkout"))
        self.assertNotIn("coupon_code", page.context["form"].fields)
        self.assertNotContains(page, 'name="coupon_code"')
        # The summary strikes through the list price and shows the discounted one.
        self.assertEqual(page.context["rows"][0]["final_price"], 36_000_000)
        self.assertEqual(page.context["rows"][0]["discount_percent"], 10)
        self.assertContains(page, "price-was")
        self.assertContains(page, "price-now")
        self.assertContains(page, "discount-badge")

        self.client.post(reverse("orders:checkout"), SHIPPING)
        order = self.last_order(self.buyer)
        self.assertEqual(order.discount_amount, 4_000_000)
        self.assertEqual(order.total, 36_000_000)
        self.assertEqual(order.coupon_code, "OFF10")
        self.assertNotIn("cart_coupon_code", self.client.session)


class PaymentFlowTests(OrderFlowMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.build_fixture()

    def setUp(self):
        self.add_to_cart(self.buyer)
        self.checkout(self.buyer)
        self.order = self.last_order(self.buyer)

    def test_successful_payment_marks_order_paid_and_listing_sold(self):
        response = self.pay(self.buyer, self.order, ok=True)
        self.assertEqual(response.status_code, 200)

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertIsNotNone(self.order.paid_at)
        payment = self.order.payments.get()
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)
        self.assertTrue(payment.ref_id.startswith("SBX-"))
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, Listing.Status.SOLD)

    def test_sold_item_appears_on_seller_sales_page(self):
        self.pay(self.buyer, self.order, ok=True)
        self.client.force_login(self.seller)
        response = self.client.get(reverse("orders:sales"))
        self.assertEqual(response.context["totals"]["count"], 1)
        self.assertEqual(response.context["totals"]["total"], 40_000_000)

    def test_sales_page_hides_buyer_address_and_phone(self):
        self.pay(self.buyer, self.order, ok=True)
        self.client.force_login(self.seller)
        response = self.client.get(reverse("orders:sales"))
        self.assertContains(response, self.order.recipient_name)
        self.assertNotContains(response, self.order.address)
        self.assertNotContains(response, self.order.phone)

    def test_failed_payment_keeps_order_pending(self):
        self.pay(self.buyer, self.order, ok=False)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PENDING_PAYMENT)
        self.assertEqual(self.order.payments.get().status, Payment.Status.FAILED)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, Listing.Status.PUBLISHED)

    def test_callback_is_idempotent(self):
        self.pay(self.buyer, self.order, ok=True)
        self.order.refresh_from_db()
        first_paid_at = self.order.paid_at

        payment = self.order.payments.get()
        self.client.force_login(self.buyer)
        self.client.get(reverse("orders:payment_callback"), {"Authority": payment.authority, "Status": "OK"})

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertEqual(self.order.paid_at, first_paid_at)
        self.assertEqual(self.order.payments.filter(status=Payment.Status.SUCCEEDED).count(), 1)

    def test_callback_rejects_another_users_payment(self):
        payment = self.order.payments.get()
        self.client.force_login(self.other_buyer)
        response = self.client.get(reverse("orders:payment_callback"), {"Authority": payment.authority, "Status": "OK"})
        self.assertEqual(response.status_code, 404)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PENDING_PAYMENT)

    def test_callback_without_authority_is_404(self):
        self.client.force_login(self.buyer)
        response = self.client.get(reverse("orders:payment_callback"))
        self.assertEqual(response.status_code, 404)

    def test_other_user_cannot_view_order(self):
        self.client.force_login(self.other_buyer)
        response = self.client.get(self.order.get_absolute_url())
        self.assertEqual(response.status_code, 404)

    def test_late_payment_after_listing_sold_becomes_conflict(self):
        Listing.objects.filter(pk=self.listing.pk).update(status=Listing.Status.SOLD)
        response = self.pay(self.buyer, self.order, ok=True)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CONFLICT)
        self.assertContains(response, "پشتیبانی")

    def test_pending_order_expires_and_releases_listing(self):
        Order.objects.filter(pk=self.order.pk).update(created_at=timezone.now() - timedelta(minutes=31))
        self.assertEqual(release_stale_orders(), 1)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.EXPIRED)

        self.add_to_cart(self.other_buyer)
        self.checkout(self.other_buyer)
        self.assertEqual(Order.objects.filter(buyer=self.other_buyer).count(), 1)

    def test_expired_order_can_still_be_paid_if_listing_is_free(self):
        Order.objects.filter(pk=self.order.pk).update(created_at=timezone.now() - timedelta(minutes=31))
        release_stale_orders()
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.EXPIRED)
        self.pay(self.buyer, self.order, ok=True)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PAID)

    def test_expired_order_cannot_be_retried(self):
        Order.objects.filter(pk=self.order.pk).update(created_at=timezone.now() - timedelta(minutes=31))
        self.client.force_login(self.buyer)
        self.client.post(reverse("orders:pay", args=[self.order.number]))
        self.assertEqual(self.order.payments.count(), 1)

    def test_pending_order_can_be_retried(self):
        self.client.force_login(self.buyer)
        response = self.client.post(reverse("orders:pay", args=[self.order.number]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.order.payments.count(), 2)

    def test_order_history_lists_orders(self):
        self.client.force_login(self.buyer)
        response = self.client.get(reverse("orders:list"))
        self.assertContains(response, self.order.number)

    @override_settings(PAYMENT_GATEWAY="zarinpal", ZARINPAL_MERCHANT_ID="")
    def test_sandbox_page_is_disabled_when_real_gateway_is_configured(self):
        payment = self.order.payments.get()
        self.client.force_login(self.buyer)
        response = self.client.get(reverse("orders:sandbox_pay", args=[payment.authority]))
        self.assertEqual(response.status_code, 404)


class ZarinPalGatewayTests(TestCase):
    def test_request_payment_uses_rial_and_returns_start_pay_url(self):
        gateway = ZarinPalGateway(merchant_id="merchant-test", sandbox=False)
        with mock.patch.object(
            ZarinPalGateway,
            "_post_json",
            return_value={"data": {"code": 100, "authority": "A0001"}, "errors": []},
        ) as post:
            result = gateway.request_payment(
                amount_toman=40_000_000,
                description="test",
                callback_url="http://127.0.0.1:8000/orders/payment/callback/",
                order_number="BQ1",
            )
        self.assertEqual(result.authority, "A0001")
        self.assertEqual(result.redirect_url, "https://www.zarinpal.com/pg/StartPay/A0001")
        payload = post.call_args.args[1]
        self.assertEqual(payload["amount"], 400_000_000)
        self.assertEqual(payload["merchant_id"], "merchant-test")

    def test_request_payment_failure_raises(self):
        gateway = ZarinPalGateway(merchant_id="merchant-test", sandbox=True)
        with mock.patch.object(ZarinPalGateway, "_post_json", return_value={"data": {"code": -9}}):
            with self.assertRaises(PaymentError):
                gateway.request_payment(amount_toman=1, description="x", callback_url="http://x", order_number="BQ1")

    def test_verify_success_and_failure(self):
        gateway = ZarinPalGateway(merchant_id="merchant-test", sandbox=True)
        with mock.patch.object(
            ZarinPalGateway, "_post_json", return_value={"data": {"code": 100, "ref_id": 987654}}
        ):
            ok = gateway.verify(authority="A1", amount_toman=10)
        self.assertEqual(ok, GatewayVerification(success=True, ref_id="987654"))

        with mock.patch.object(ZarinPalGateway, "_post_json", return_value={"data": {"code": -54}}):
            self.assertFalse(gateway.verify(authority="A1", amount_toman=10).success)

    def test_merchant_id_is_required(self):
        with self.assertRaises(ImproperlyConfigured):
            ZarinPalGateway(merchant_id="", sandbox=True)
