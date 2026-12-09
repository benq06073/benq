from django.template import Context, Template
from django.test import RequestFactory, SimpleTestCase, override_settings

from apps.core.seo import (
    absolute_url,
    catalog_canonical_path,
    catalog_should_noindex,
    json_ld_dumps,
    truncate_meta,
)


@override_settings(SITE_URL="https://benq.example")
class SeoHelpersTests(SimpleTestCase):
    def test_absolute_url(self):
        self.assertEqual(absolute_url("/phones/"), "https://benq.example/phones/")
        self.assertEqual(absolute_url("https://cdn.example/a.jpg"), "https://cdn.example/a.jpg")

    def test_catalog_noindex_rules(self):
        self.assertFalse(catalog_should_noindex({}))
        self.assertFalse(catalog_should_noindex({"category": "phone", "sort": "newest"}))
        self.assertFalse(
            catalog_should_noindex({"category": "phone", "brand": "samsung", "sort": "newest"})
        )
        self.assertTrue(catalog_should_noindex({"q": "iphone"}))
        self.assertTrue(catalog_should_noindex({"category": "phone", "city": "تهران"}))
        self.assertTrue(catalog_should_noindex({"category": "phone", "sort": "price_asc"}))

    def test_catalog_canonical(self):
        self.assertEqual(catalog_canonical_path({"category": "phone"}), "/phones/?category=phone")
        self.assertEqual(
            catalog_canonical_path({"category": "phone", "brand": "samsung"}, page_number=2),
            "/phones/?category=phone&brand=samsung&page=2",
        )

    def test_truncate_meta(self):
        self.assertEqual(truncate_meta("کوتاه"), "کوتاه")
        long = "کلمه " * 80
        self.assertTrue(len(truncate_meta(long, 40)) <= 40)

    def test_json_ld_dumps_escapes_script_breakout(self):
        payload = {"description": '</script><script>alert(1)</script>'}
        dumped = json_ld_dumps(payload)
        self.assertNotIn("</script>", dumped)
        self.assertIn("\\u003C/script\\u003E", dumped)
        self.assertIn("\\u003Cscript\\u003E", dumped)


class JsonLdTemplateTagTests(SimpleTestCase):
    def test_json_ld_tag_escapes_and_applies_nonce(self):
        request = RequestFactory().get("/")
        request.csp_nonce = "test-nonce-value"
        tpl = Template("{% load seo %}{% json_ld data %}")
        html = tpl.render(
            Context(
                {
                    "request": request,
                    "csp_nonce": "test-nonce-value",
                    "data": {"description": '</script><img src=x onerror=alert(1)>'},
                }
            )
        )
        self.assertIn('nonce="test-nonce-value"', html)
        self.assertNotIn("</script><img", html)
        self.assertIn("\\u003C/script\\u003E", html)
        self.assertTrue(html.startswith('<script type="application/ld+json"'))
        self.assertTrue(html.endswith("</script>"))
