"""SMS delivery backends. Credentials never belong in source control."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


@dataclass
class SmsMessage:
    phone: str
    body: str


class SmsBackend:
    def send(self, phone: str, body: str) -> None:
        raise NotImplementedError


class NullSmsBackend(SmsBackend):
    """Fails closed when SMS is not configured — no silent success."""

    def send(self, phone: str, body: str) -> None:
        raise RuntimeError("سرویس پیامک پیکربندی نشده است.")


class MemorySmsBackend(SmsBackend):
    """Test/outbox backend — stores messages in process memory only."""

    outbox: list[SmsMessage] = []

    def send(self, phone: str, body: str) -> None:
        type(self).outbox.append(SmsMessage(phone=phone, body=body))

    @classmethod
    def clear(cls):
        cls.outbox = []


class HttpSmsBackend(SmsBackend):
    """
    Generic HTTP SMS gateway.
    Requires SMS_API_URL and SMS_API_KEY. Body template may include {phone} and {text}.
    """

    def send(self, phone: str, body: str) -> None:
        import json
        import urllib.error
        import urllib.request

        api_url = getattr(settings, "SMS_API_URL", "") or ""
        api_key = getattr(settings, "SMS_API_KEY", "") or ""
        if not api_url or not api_key:
            raise RuntimeError("SMS_API_URL / SMS_API_KEY تنظیم نشده است.")

        payload = {
            "to": phone,
            "text": body,
            "api_key": api_key,
            "sender": getattr(settings, "SMS_SENDER", "") or "",
        }
        request = urllib.request.Request(
            api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310 — URL from trusted settings
                if response.status >= 400:
                    raise RuntimeError("ارسال پیامک ناموفق بود.")
        except urllib.error.URLError as exc:
            logger.warning("sms_send_failed phone_suffix=%s", phone[-4:] if phone else "")
            raise RuntimeError("ارسال پیامک ناموفق بود.") from exc


def get_sms_backend() -> SmsBackend:
    path = getattr(settings, "SMS_BACKEND", "apps.accounts.sms.NullSmsBackend")
    return import_string(path)()
