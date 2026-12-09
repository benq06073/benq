import json
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles.storage import staticfiles_storage
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.core.pwa import (
    PRECACHE_STATIC,
    PRIVATE_PREFIXES,
    build_cache_version,
    build_precache_urls,
    build_web_manifest,
    render_service_worker,
    static_asset_url,
)


class ProgressiveWebAppTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_static_manifest_file_remains_valid_json(self):
        path = Path(settings.BASE_DIR) / "static" / "manifest.webmanifest"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["short_name"], "BENQ")
        self.assertEqual(data["display"], "standalone")
        self.assertEqual(data["start_url"], "/?source=pwa")
        self.assertEqual(data["dir"], "rtl")

    def test_dynamic_manifest_served_with_icons(self):
        response = self.client.get(reverse("core:web_manifest"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("manifest", response["Content-Type"])
        data = response.json()
        self.assertEqual(data["short_name"], "BENQ")
        self.assertEqual(data["display"], "standalone")
        self.assertEqual(data["dir"], "rtl")
        sizes = {icon["sizes"] for icon in data["icons"]}
        self.assertIn("192x192", sizes)
        self.assertIn("512x512", sizes)
        purposes = {icon.get("purpose") for icon in data["icons"]}
        self.assertIn("maskable", purposes)
        for icon in data["icons"]:
            self.assertTrue(icon["src"].startswith("/static/"))

    def test_required_icons_exist(self):
        root = Path(settings.BASE_DIR) / "static" / "img" / "pwa"
        for name in (
            "icon-192.png",
            "icon-512.png",
            "icon-512-maskable.png",
            "apple-touch-icon.png",
        ):
            self.assertTrue((root / name).is_file(), name)

    def test_service_worker_served_from_root_scope(self):
        response = self.client.get(reverse("core:service_worker"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("javascript", response["Content-Type"])
        self.assertEqual(response["Service-Worker-Allowed"], "/")
        body = response.content.decode()
        version = build_cache_version()
        self.assertEqual(response["X-BENQ-Cache-Version"], version)
        self.assertIn(version, body)
        self.assertIn("/accounts/", body)
        self.assertIn("/offline/", body)
        self.assertIn("/phones/favorites/", body)

    def test_service_worker_precache_matches_helpers(self):
        body = render_service_worker()
        precache = build_precache_urls()
        version = build_cache_version(precache)
        self.assertIn(json.dumps(version), body)
        for url in precache:
            self.assertIn(url, body)
        self.assertTrue(any(url.startswith("/static/") for url in precache))
        self.assertIn(reverse("core:offline"), precache)
        self.assertIn(reverse("core:web_manifest"), precache)

    def test_service_worker_defers_skip_waiting_on_update(self):
        body = render_service_worker()
        self.assertIn("if (!self.registration.active)", body)
        self.assertIn('type === "SKIP_WAITING"', body)
        self.assertIn("await self.skipWaiting()", body)
        # Update path requires an explicit client message; first install is gated.
        self.assertLess(body.count("skipWaiting"), 4)

    def test_service_worker_bypasses_http_cache_for_static(self):
        body = render_service_worker()
        self.assertIn('cache: "reload"', body)
        self.assertIn("networkFirstStatic", body)

    def test_service_worker_never_caches_private_prefixes(self):
        body = render_service_worker()
        for prefix in PRIVATE_PREFIXES:
            self.assertIn(prefix, body)
        self.assertIn("isPrivatePath", body)
        self.assertIn("networkFirstNavigation", body)
        self.assertIn("Never cache HTML navigations", body)

    def test_cache_version_changes_when_precache_urls_change(self):
        base = build_precache_urls()
        altered = list(base) + ["/static/__test_marker__.css"]
        self.assertNotEqual(build_cache_version(base), build_cache_version(altered))

    def test_cache_version_changes_when_precache_file_bytes_change(self):
        from apps.core import pwa as pwa_mod

        before = build_cache_version()
        original = pwa_mod._static_content_fingerprint

        def fake_fingerprint():
            return "content-changed-" + original()

        pwa_mod._static_content_fingerprint = fake_fingerprint
        self.addCleanup(setattr, pwa_mod, "_static_content_fingerprint", original)
        after = build_cache_version()
        self.assertNotEqual(before, after)

    def test_offline_page_is_private_to_crawlers(self):
        response = self.client.get(reverse("core:offline"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "اتصال اینترنت قطع است")
        self.assertContains(response, "noindex")

    def test_public_shell_exposes_pwa_metadata(self):
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn('rel="manifest"', body)
        self.assertIn(reverse("core:web_manifest"), body)
        self.assertIn("apple-mobile-web-app-capable", body)
        self.assertIn("apple-mobile-web-app-title", body)
        self.assertIn("apple-touch-icon", body)
        self.assertIn("viewport-fit=cover", body)
        self.assertIn("js/pwa.js", body)
        self.assertIn('data-pwa-enabled="1"', body)
        self.assertIn("نصب اپلیکیشن", body)
        self.assertIn("data-pwa-update-toast", body)
        self.assertIn("نسخه جدید BENQ آماده است", body)
        self.assertIn("data-pwa-update-apply", body)

    @override_settings(PWA_ENABLED=False)
    def test_can_disable_pwa_assets(self):
        response = self.client.get(reverse("core:home"))
        body = response.content.decode()
        self.assertIn('data-pwa-enabled="0"', body)
        self.assertNotIn("js/pwa.js", body)

    def test_robots_disallows_sw_and_offline(self):
        response = self.client.get(reverse("core:robots"))
        text = response.content.decode()
        self.assertIn("Disallow: /offline/", text)
        self.assertIn("Disallow: /sw.js", text)

    def test_precache_static_sources_exist_on_disk(self):
        root = Path(settings.BASE_DIR) / "static"
        for name in PRECACHE_STATIC:
            self.assertTrue((root / name).is_file(), name)

    def test_organization_schema_logo_uses_static_storage(self):
        from apps.core.seo import organization_schema

        logo = organization_schema()["logo"]
        self.assertIn(static_asset_url("img/favicon.svg").lstrip("/"), logo)


class HashedStaticCollectTests(TestCase):
    """Ensure Manifest/WhiteNoise storage can resolve every PWA precache asset."""

    def test_compressed_manifest_collectstatic_resolves_precache(self):
        tmp = tempfile.mkdtemp(prefix="benq-static-")
        self.addCleanup(shutil.rmtree, tmp, True)

        with self.settings(
            STATIC_ROOT=tmp,
            STORAGES={
                "default": {
                    "BACKEND": "django.core.files.storage.FileSystemStorage",
                },
                "staticfiles": {
                    "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
                },
            },
            WHITENOISE_MANIFEST_STRICT=True,
            WHITENOISE_KEEP_ONLY_HASHED_FILES=False,
        ):
            call_command("collectstatic", interactive=False, verbosity=0, clear=True)

            missing = []
            for name in PRECACHE_STATIC:
                try:
                    url = staticfiles_storage.url(name)
                except ValueError:
                    missing.append(name)
                    continue
                self.assertTrue(url.startswith("/static/"), url)
                relative = url[len("/static/") :]
                self.assertTrue(
                    (Path(tmp) / relative).is_file() or (Path(tmp) / name).is_file(),
                    f"missing collected file for {name} -> {url}",
                )
                # Content-hashed filenames include a hash before the extension.
                stem = Path(relative).stem
                self.assertRegex(stem, r".+\.[0-9a-fA-F]{8,}", relative)

            self.assertEqual(missing, [])

            manifest = build_web_manifest()
            for icon in manifest["icons"]:
                self.assertTrue(icon["src"].startswith("/static/"))
                rel = icon["src"][len("/static/") :]
                self.assertTrue((Path(tmp) / rel).is_file(), icon["src"])

            sw = render_service_worker()
            version = build_cache_version()
            self.assertIn(version, sw)
            for url in build_precache_urls():
                self.assertIn(url, sw)
