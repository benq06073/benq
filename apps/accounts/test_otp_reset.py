from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts import otp as otp_mod
from apps.accounts.models import User
from apps.accounts.sms import MemorySmsBackend


@override_settings(SMS_BACKEND="apps.accounts.sms.MemorySmsBackend")
class PasswordResetOtpTests(TestCase):
    def setUp(self):
        cache.clear()
        MemorySmsBackend.clear()
        self.client = Client()
        self.user = User.objects.create_user(phone="09121110000", password="Old-Pass-12345")

    def _request_reset(self, phone="09121110000"):
        return self.client.post(reverse("accounts:password_reset"), {"phone": phone})

    def _extract_code(self):
        self.assertTrue(MemorySmsBackend.outbox)
        body = MemorySmsBackend.outbox[-1].body
        digits = "".join(ch for ch in body if ch.isdigit())
        return digits[:6]

    def test_otp_generation_is_six_digits(self):
        code = otp_mod.generate_code()
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())

    def test_otp_not_stored_plaintext(self):
        otp_mod.store_otp(self.user.phone, "123456")
        payload = cache.get(otp_mod._otp_key(self.user.phone))
        self.assertIsInstance(payload, dict)
        self.assertNotEqual(payload.get("digest"), "123456")
        self.assertNotIn("123456", str(payload))

    def test_enumeration_safe_response_for_unknown_phone(self):
        response = self._request_reset("09129999999")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("accounts:password_reset_verify"))
        self.assertFalse(MemorySmsBackend.outbox)

    def test_successful_reset_flow(self):
        self._request_reset()
        code = self._extract_code()
        verify = self.client.post(
            reverse("accounts:password_reset_verify"),
            {"phone": self.user.phone, "code": code},
        )
        self.assertEqual(verify.status_code, 302)
        self.assertEqual(verify.url, reverse("accounts:password_reset_confirm"))
        confirm = self.client.post(
            reverse("accounts:password_reset_confirm"),
            {"password1": "Brand-New-Pass-9", "password2": "Brand-New-Pass-9"},
        )
        self.assertEqual(confirm.status_code, 302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Brand-New-Pass-9"))

    def test_otp_reuse_blocked(self):
        self._request_reset()
        code = self._extract_code()
        self.client.post(
            reverse("accounts:password_reset_verify"),
            {"phone": self.user.phone, "code": code},
        )
        # Clear session so we exercise OTP path again.
        self.client.session.flush()
        again = self.client.post(
            reverse("accounts:password_reset_verify"),
            {"phone": self.user.phone, "code": code},
        )
        self.assertEqual(again.status_code, 200)
        self.assertContains(again, "نامعتبر")

    def test_otp_expiration(self):
        otp_mod.store_otp(self.user.phone, "654321")
        cache.delete(otp_mod._otp_key(self.user.phone))
        self.assertFalse(otp_mod.verify_otp(self.user.phone, "654321"))

    def test_brute_force_clears_otp(self):
        otp_mod.store_otp(self.user.phone, "111222")
        for _ in range(otp_mod.OTP_MAX_VERIFY_ATTEMPTS):
            self.assertFalse(otp_mod.verify_otp(self.user.phone, "000000"))
        self.assertFalse(otp_mod.verify_otp(self.user.phone, "111222"))

    def test_request_rate_limit(self):
        for _ in range(otp_mod.OTP_REQUEST_LIMIT):
            self._request_reset()
        blocked = self._request_reset()
        self.assertEqual(blocked.status_code, 200)
        self.assertContains(blocked, "محدود")

    def test_cannot_confirm_without_verified_session(self):
        response = self.client.get(reverse("accounts:password_reset_confirm"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("accounts:password_reset"))

    def test_reset_invalidates_existing_sessions(self):
        other = Client()
        assert other.login(phone=self.user.phone, password="Old-Pass-12345")
        session_key = other.session.session_key
        self.assertTrue(Session.objects.filter(session_key=session_key).exists())

        self._request_reset()
        code = self._extract_code()
        self.client.post(
            reverse("accounts:password_reset_verify"),
            {"phone": self.user.phone, "code": code},
        )
        self.client.post(
            reverse("accounts:password_reset_confirm"),
            {"password1": "Fresh-Pass-8888", "password2": "Fresh-Pass-8888"},
        )
        self.assertFalse(
            Session.objects.filter(session_key=session_key, expire_date__gte=timezone.now()).exists()
        )

    def test_otp_absent_from_http_responses(self):
        response = self._request_reset()
        code = self._extract_code()
        self.assertNotIn(code.encode(), response.content)
        follow = self.client.get(reverse("accounts:password_reset_verify"))
        self.assertNotContains(follow, code)
        self.assertNotContains(follow, "کد بازیابی BENQ:")
