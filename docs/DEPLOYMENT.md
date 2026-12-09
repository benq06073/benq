# BENQ Production Deployment

## Required settings module

Production processes **must** load:

```bash
export DJANGO_SETTINGS_MODULE=config.settings.production
```

`config/wsgi.py` and `config/asgi.py` default to this module. Local `manage.py` defaults to `config.settings.development` and must not be used as the production entrypoint.

## Secrets and environment

Generate a strong secret (do not commit the value):

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Required production environment variables:

| Variable | Notes |
|---|---|
| `SECRET_KEY` | Strong unique value; never reuse the development key |
| `DATABASE_URL` | PostgreSQL URL (`postgres://` / `postgresql://`) |
| `ALLOWED_HOSTS` | Explicit hostnames only — no `*` |
| `PAYMENT_GATEWAY` | Must be `zarinpal` (sandbox rejected) |
| `CSRF_TRUSTED_ORIGINS` | HTTPS origins that post forms, e.g. `https://benq.example` |
| `SITE_URL` | Public HTTPS origin for callbacks |

Optional / conditional:

| Variable | Notes |
|---|---|
| `USE_X_FORWARDED_PROTO` | `True` only behind a trusted TLS-terminating proxy |
| `SECURE_SSL_REDIRECT` | Default `True` |
| `SECURE_HSTS_SECONDS` | Default 30 days |
| `SECURE_HSTS_PRELOAD` | Keep `False` until every hostname serves HTTPS |
| `CSP_ENFORCE` | Default `True` (enforced). Set `False` only for temporary report-only debugging |
| `CSP_IMG_SRC_EXTRA` | Extra image CDN origins |
| `SMS_BACKEND` | e.g. `apps.accounts.sms.HttpSmsBackend` |
| `SMS_API_URL` / `SMS_API_KEY` / `SMS_SENDER` | Provider credentials |

Startup fails safely when `SECRET_KEY` is missing/weak, `ALLOWED_HOSTS` is empty/`*`, DB is not Postgres, or payments stay on sandbox.

## Dependency installs

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.lock
```

Update procedure:

1. Change ranged pins in `requirements.txt` only when intentional.
2. Recreate the lock: `pip install -r requirements.txt && pip freeze > requirements.lock`
3. Run `pip-audit -r requirements.lock --strict`
4. Run the test suite before merging.

## Pre-flight checks

```bash
DJANGO_SETTINGS_MODULE=config.settings.production python manage.py check --deploy
```

Do not rotate live credentials or change production roles from developer machines without explicit approval.
