from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403

DEBUG = False
SECRET_KEY = env("SECRET_KEY", default="")  # noqa: F405
if not SECRET_KEY or SECRET_KEY.startswith(("dev-only", "replace-with")):
    raise ImproperlyConfigured("SECRET_KEY تولید را در محیط تنظیم کنید.")

if not DATABASE_URL.startswith(("postgres://", "postgresql://")):  # noqa: F405
    raise ImproperlyConfigured("در تولید باید PostgreSQL در DATABASE_URL تنظیم شود.")

if PAYMENT_GATEWAY == "sandbox":  # noqa: F405
    raise ImproperlyConfigured("در تولید باید PAYMENT_GATEWAY=zarinpal باشد.")  # noqa: F405

# WhiteNoise serves collected static files (collectstatic) when no web server does.
_security_index = MIDDLEWARE.index("django.middleware.security.SecurityMiddleware")
MIDDLEWARE.insert(_security_index + 1, "whitenoise.middleware.WhiteNoiseMiddleware")

# Render free has no nginx media mount. VPS/nginx deploys should set SERVE_MEDIA=False.
SERVE_MEDIA = env.bool("SERVE_MEDIA", default=True)  # noqa: F405

# Hashed filenames + brotli/gzip companions. Keep unhashed copies so any rare
# hardcoded /static/... references still resolve during rollout.
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}
WHITENOISE_KEEP_ONLY_HASHED_FILES = False
WHITENOISE_MANIFEST_STRICT = True

# Set USE_X_FORWARDED_PROTO=True only when a trusted reverse proxy terminates TLS
# and sets X-Forwarded-Proto. Otherwise SECURE_SSL_REDIRECT can redirect in a loop.
if env.bool("USE_X_FORWARDED_PROTO", default=False):  # noqa: F405
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")  # noqa: F405
if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured("ALLOWED_HOSTS تولید باید فهرست صریح دامنه‌ها باشد (بدون *).")

CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])  # noqa: F405
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)  # noqa: F405
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
# HSTS preload is opt-in: only enable after all hostnames serve HTTPS.
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=60 * 60 * 24 * 30)  # noqa: F405
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", default=True)  # noqa: F405
SECURE_HSTS_PRELOAD = env.bool("SECURE_HSTS_PRELOAD", default=False)  # noqa: F405
# Enforced by default; set CSP_ENFORCE=False only for temporary report-only debugging.
CSP_ENFORCE = env.bool("CSP_ENFORCE", default=True)  # noqa: F405
CSP_UPGRADE_INSECURE_REQUESTS = env.bool("CSP_UPGRADE_INSECURE_REQUESTS", default=True)  # noqa: F405

