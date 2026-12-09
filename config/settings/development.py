from .base import *  # noqa: F403

DEBUG = env.bool("DEBUG", default=True)  # noqa: F405
SECRET_KEY = env(  # noqa: F405
    "SECRET_KEY",
    default="dev-only-benq-not-for-production",
)
ALLOWED_HOSTS = env.list(  # noqa: F405
    "ALLOWED_HOSTS",
    default=["127.0.0.1", "localhost", "testserver", "192.168.1.12", "*"],
)

# Unhashed static URLs for fast local iteration. Production uses
# CompressedManifestStaticFilesStorage (see production.py). The service worker
# switches to network-first for /static/ when DEBUG is True.
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}
