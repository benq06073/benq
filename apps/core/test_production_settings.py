import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parents[2]


def _run_production_import(environ: dict) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env.update(environ)
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.production"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    code = (
        "import django\n"
        "django.setup()\n"
        "from django.conf import settings\n"
        "assert settings.DEBUG is False\n"
        "assert settings.SESSION_COOKIE_SECURE is True\n"
        "assert settings.CSRF_COOKIE_SECURE is True\n"
        "assert settings.CSRF_COOKIE_HTTPONLY is True\n"
        "assert settings.SECURE_CONTENT_TYPE_NOSNIFF is True\n"
        "assert settings.X_FRAME_OPTIONS == 'DENY'\n"
        "assert '*' not in settings.ALLOWED_HOSTS\n"
        "print('ok')\n"
    )
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


class ProductionSettingsTests(SimpleTestCase):
    def test_missing_secret_key_fails(self):
        result = _run_production_import(
            {
                "SECRET_KEY": "",
                "DATABASE_URL": "postgres://user:pass@localhost:5432/benq",
                "PAYMENT_GATEWAY": "zarinpal",
                "ALLOWED_HOSTS": "benq.example",
            }
        )
        self.assertNotEqual(result.returncode, 0)
        combined = f"{result.stdout or ''}{result.stderr or ''}"
        self.assertIn("SECRET_KEY", combined)

    def test_wildcard_allowed_hosts_fails(self):
        result = _run_production_import(
            {
                "SECRET_KEY": "prod-secret-key-with-enough-entropy-123456",
                "DATABASE_URL": "postgres://user:pass@localhost:5432/benq",
                "PAYMENT_GATEWAY": "zarinpal",
                "ALLOWED_HOSTS": "*",
            }
        )
        self.assertNotEqual(result.returncode, 0)
        combined = f"{result.stdout or ''}{result.stderr or ''}"
        self.assertIn("ALLOWED_HOSTS", combined)

    def test_valid_production_settings_load(self):
        result = _run_production_import(
            {
                "SECRET_KEY": "prod-secret-key-with-enough-entropy-123456",
                "DATABASE_URL": "postgres://user:pass@localhost:5432/benq",
                "PAYMENT_GATEWAY": "zarinpal",
                "ALLOWED_HOSTS": "benq.example,www.benq.example",
                "CSRF_TRUSTED_ORIGINS": "https://benq.example",
            }
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ok", result.stdout)


class DeployEntrypointTests(SimpleTestCase):
    def test_wsgi_defaults_to_production(self):
        text = (ROOT / "config" / "wsgi.py").read_text(encoding="utf-8")
        self.assertIn('setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")', text)

    def test_asgi_defaults_to_production(self):
        text = (ROOT / "config" / "asgi.py").read_text(encoding="utf-8")
        self.assertIn('setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")', text)

    def test_manage_py_defaults_to_development(self):
        text = (ROOT / "manage.py").read_text(encoding="utf-8")
        self.assertIn('setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")', text)
