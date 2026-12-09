"""Functional checks that key pages remain usable under enforced CSP."""

from __future__ import annotations

import re

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.models import Brand, Listing
from apps.catalog.test_dashboard import make_listing


SCRIPT_TAG_RE = re.compile(r"<script\b([^>]*)>", re.IGNORECASE)
NONCE_ATTR_RE = re.compile(r'\bnonce="([^"]*)"', re.IGNORECASE)
INLINE_HANDLER_RE = re.compile(
    r"\s(on\w+|formaction)\s*=",
    re.IGNORECASE,
)


@override_settings(CSP_ENFORCE=True, CSP_ENABLED=True)
class EnforcedCspPageTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.seller = User.objects.create_user(phone="09121110001", password="x-pass-12345")
        self.brand = Brand.objects.create(name="Apple", slug="apple-csp", group="apple")
        self.listing = make_listing(
            self.seller,
            self.brand,
            "csp-phone",
            Listing.Status.PUBLISHED,
            model_name_en="csp-phone",
        )

    def _assert_enforced_csp(self, response, path: str):
        self.assertEqual(response.status_code, 200, path)
        self.assertIn("Content-Security-Policy", response, path)
        self.assertNotIn("Content-Security-Policy-Report-Only", response, path)
        policy = response["Content-Security-Policy"]
        self.assertIn("script-src 'self' 'nonce-", policy, path)
        self.assertNotIn("unsafe-eval", policy, path)

        marker = "'nonce-"
        start = policy.index(marker) + len(marker)
        end = policy.index("'", start)
        nonce = policy[start:end]
        body = response.content.decode()

        self.assertIsNone(INLINE_HANDLER_RE.search(body), f"inline handler on {path}")

        for attrs in SCRIPT_TAG_RE.findall(body):
            match = NONCE_ATTR_RE.search(attrs)
            self.assertIsNotNone(match, f"script without nonce on {path}: {attrs}")
            self.assertEqual(match.group(1), nonce, path)

        if "application/ld+json" in body:
            self.assertIn(
                f'<script type="application/ld+json" nonce="{nonce}">',
                body,
                path,
            )

    def test_public_pages_under_enforced_csp(self):
        paths = [
            reverse("core:home"),
            reverse("catalog:list"),
            self.listing.get_absolute_url(),
            reverse("shops:list"),
            reverse("accounts:login"),
        ]
        for path in paths:
            self._assert_enforced_csp(self.client.get(path), path)

    def test_authenticated_pages_under_enforced_csp(self):
        self.client.force_login(self.seller)
        paths = [
            reverse("catalog:mine"),
            reverse("catalog:compare"),
            reverse("orders:cart"),
        ]
        for path in paths:
            self._assert_enforced_csp(self.client.get(path), path)
