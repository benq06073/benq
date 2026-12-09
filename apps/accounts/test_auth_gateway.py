from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import User


class AuthGatewayTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client()
        self.url = reverse("accounts:login")
        self.existing = User.objects.create_user(
            phone="09121112233",
            password="Correct-Pass-1",
            first_name="علی",
            city="تهران",
        )

    def test_existing_phone_asks_for_password_then_logs_in(self):
        step = self.client.post(self.url, {"phone": self.existing.phone, "action": "continue"})
        self.assertEqual(step.status_code, 302)
        page = self.client.get(self.url)
        self.assertContains(page, "رمز عبور")
        self.assertContains(page, self.existing.phone)

        login_resp = self.client.post(
            self.url,
            {"password": "Correct-Pass-1", "action": "continue"},
        )
        self.assertEqual(login_resp.status_code, 302)
        self.assertTrue(login_resp.wsgi_request.user.is_authenticated)

    def test_unknown_phone_opens_register(self):
        step = self.client.post(self.url, {"phone": "09129998877", "action": "continue"})
        self.assertEqual(step.status_code, 302)
        page = self.client.get(self.url)
        self.assertContains(page, "ثبت‌نام")
        self.assertContains(page, "09129998877")

        created = self.client.post(
            self.url,
            {
                "first_name": "سارا",
                "last_name": "تست",
                "phone": "09129998877",
                "city": "تهران",
                "role": "buyer",
                "shop_name": "",
                "password1": "Benq-demo-1404",
                "password2": "Benq-demo-1404",
                "action": "continue",
            },
        )
        self.assertEqual(created.status_code, 302)
        self.assertTrue(User.objects.filter(phone="09129998877", role=User.Role.BUYER).exists())

    def test_register_url_redirects_to_login(self):
        response = self.client.get(reverse("accounts:register"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, self.url)

    def test_wrong_password_stays_on_password_step(self):
        self.client.post(self.url, {"phone": self.existing.phone, "action": "continue"})
        response = self.client.post(
            self.url,
            {"password": "wrong-pass", "action": "continue"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "رمز عبور نادرست")
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_reset_clears_phone_step(self):
        self.client.post(self.url, {"phone": self.existing.phone, "action": "continue"})
        response = self.client.get(f"{self.url}?reset=1")
        self.assertEqual(response.status_code, 302)
        page = self.client.get(self.url)
        self.assertContains(page, "شماره موبایل")
        self.assertNotContains(page, "رمز عبور حساب")
