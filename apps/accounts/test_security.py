from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.throttling import LOGIN_MAX_ATTEMPTS
from apps.catalog.validators import validate_brand_logo


class AuthThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(phone="09121112233", password="Correct-Pass-1")
        self.client = Client()

    def test_login_throttle_after_failures(self):
        url = reverse("accounts:login")
        # Phone step consumes one attempt; remaining wrong passwords exhaust the limit.
        self.client.post(url, {"phone": self.user.phone, "action": "continue"})
        for _ in range(LOGIN_MAX_ATTEMPTS - 1):
            self.client.post(url, {"password": "wrong-pass", "action": "continue"})
        response = self.client.post(url, {"password": "Correct-Pass-1", "action": "continue"})
        self.assertContains(response, "تعداد تلاش", status_code=200)
        user = response.wsgi_request.user
        self.assertFalse(getattr(user, "is_authenticated", False))


class PasswordChangeTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(phone="09123334455", password="Old-Pass-123")
        self.client = Client()
        assert self.client.login(phone=self.user.phone, password="Old-Pass-123")

    def test_password_change(self):
        response = self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": "Old-Pass-123",
                "new_password1": "New-Pass-4567",
                "new_password2": "New-Pass-4567",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("New-Pass-4567"))


class UploadSecurityTests(TestCase):
    def test_svg_logo_rejected(self):
        uploaded = SimpleUploadedFile(
            "evil.svg",
            b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
            content_type="image/svg+xml",
        )
        with self.assertRaises(ValidationError):
            validate_brand_logo(uploaded)
