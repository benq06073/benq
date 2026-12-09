import os

from django.core.wsgi import get_wsgi_application

# Secure default for process managers: production unless explicitly overridden.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")
application = get_wsgi_application()
