"""Payment gateway adapters.

BENQ never sees card data: the browser is redirected to the gateway, and the
gateway redirects back with an authority code that is verified server-side.
Gateway secrets (merchant id) come from environment variables only.
"""

import json
import secrets
import urllib.error
import urllib.request
from dataclasses import dataclass

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse

GATEWAY_TIMEOUT_SECONDS = 15

# ZarinPal v4 expects the amount in rial; BENQ stores prices in toman.
TOMAN_TO_RIAL = 10


class PaymentError(Exception):
    pass


@dataclass(frozen=True)
class GatewayRequest:
    authority: str
    redirect_url: str


@dataclass(frozen=True)
class GatewayVerification:
    success: bool
    ref_id: str = ""


class SandboxGateway:
    """Local simulator used in development and tests. Enabled only via PAYMENT_GATEWAY=sandbox."""

    name = "sandbox"
    CACHE_PREFIX = "sandbox-payment:"

    def request_payment(self, *, amount_toman, description, callback_url, order_number):
        authority = "SBX" + secrets.token_hex(16)
        return GatewayRequest(authority=authority, redirect_url=reverse("orders:sandbox_pay", args=[authority]))

    def record_outcome(self, authority, *, success):
        cache.set(self.CACHE_PREFIX + authority, "ok" if success else "nok", timeout=60 * 60)

    def verify(self, *, authority, amount_toman):
        outcome = cache.get(self.CACHE_PREFIX + authority)
        if outcome == "ok":
            return GatewayVerification(success=True, ref_id="SBX-" + authority[-10:])
        return GatewayVerification(success=False)


class ZarinPalGateway:
    name = "zarinpal"

    def __init__(self, *, merchant_id, sandbox=False):
        if not merchant_id:
            raise ImproperlyConfigured("ZARINPAL_MERCHANT_ID در متغیرهای محیطی تنظیم نشده است.")
        self.merchant_id = merchant_id
        if sandbox:
            self.api_base = "https://sandbox.zarinpal.com/pg/v4/payment"
            self.start_pay_base = "https://sandbox.zarinpal.com/pg/StartPay/"
        else:
            self.api_base = "https://api.zarinpal.com/pg/v4/payment"
            self.start_pay_base = "https://www.zarinpal.com/pg/StartPay/"

    def request_payment(self, *, amount_toman, description, callback_url, order_number):
        data = self._post_json(
            f"{self.api_base}/request.json",
            {
                "merchant_id": self.merchant_id,
                "amount": int(amount_toman) * TOMAN_TO_RIAL,
                "callback_url": callback_url,
                "description": description[:255],
                "metadata": {"order_number": order_number},
            },
        )
        code = data.get("data", {}).get("code")
        authority = data.get("data", {}).get("authority", "")
        if code != 100 or not authority:
            raise PaymentError("درگاه پرداخت درخواست را نپذیرفت. لطفاً دوباره تلاش کنید.")
        return GatewayRequest(authority=authority, redirect_url=self.start_pay_base + authority)

    def verify(self, *, authority, amount_toman):
        data = self._post_json(
            f"{self.api_base}/verify.json",
            {
                "merchant_id": self.merchant_id,
                "amount": int(amount_toman) * TOMAN_TO_RIAL,
                "authority": authority,
            },
        )
        result = data.get("data", {})
        if result.get("code") in (100, 101):
            return GatewayVerification(success=True, ref_id=str(result.get("ref_id", "")))
        return GatewayVerification(success=False)

    def _post_json(self, url, payload):
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=GATEWAY_TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise PaymentError("ارتباط با درگاه پرداخت برقرار نشد. لطفاً دوباره تلاش کنید.") from exc


def get_gateway():
    name = settings.PAYMENT_GATEWAY
    if name == "sandbox":
        return SandboxGateway()
    if name == "zarinpal":
        return ZarinPalGateway(merchant_id=settings.ZARINPAL_MERCHANT_ID, sandbox=settings.ZARINPAL_SANDBOX)
    raise ImproperlyConfigured(f"درگاه پرداخت نامعتبر است: {name}")


def callback_url():
    return settings.SITE_URL.rstrip("/") + reverse("orders:payment_callback")
