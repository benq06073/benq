from django.test import Client, TestCase, override_settings
from django.urls import reverse


class ContentSecurityPolicyTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_enforce_header_by_default(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("Content-Security-Policy", response)
        self.assertNotIn("Content-Security-Policy-Report-Only", response)
        policy = response["Content-Security-Policy"]
        self.assertIn("default-src 'self'", policy)
        self.assertIn("object-src 'none'", policy)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertIn("base-uri 'self'", policy)
        self.assertIn("script-src 'self' 'nonce-", policy)
        self.assertNotIn("unsafe-eval", policy)

    @override_settings(CSP_ENFORCE=False)
    def test_report_only_when_disabled(self):
        response = self.client.get(reverse("core:home"))
        self.assertIn("Content-Security-Policy-Report-Only", response)
        self.assertNotIn("Content-Security-Policy", response)

    @override_settings(CSP_ENABLED=False)
    def test_can_disable_csp(self):
        response = self.client.get(reverse("core:home"))
        self.assertNotIn("Content-Security-Policy", response)
        self.assertNotIn("Content-Security-Policy-Report-Only", response)

    def test_templates_emit_matching_nonce(self):
        response = self.client.get(reverse("core:home"))
        policy = response["Content-Security-Policy"]
        # Nonce token appears both in header and script tags.
        marker = "'nonce-"
        start = policy.index(marker) + len(marker)
        end = policy.index("'", start)
        nonce = policy[start:end]
        body = response.content.decode()
        self.assertIn(f'nonce="{nonce}"', body)
        self.assertIn(f'<script type="application/ld+json" nonce="{nonce}">', body)
        self.assertNotIn("onsubmit=", body)
