# BENQ Security Policy

Security is a continuous engineering requirement for BENQ (Django + Channels + DRF).

## Supported surfaces

- Public SSR pages (`/`, `/phones/`, `/shops/`)
- Authenticated buyer/seller flows (cart, orders, messaging, listings)
- Staff panel (`/panel/`) and Django Admin (`/admin/`)
- Public read-only listings API (`/api/`)
- WebSocket chat (`/ws/...` via Channels)
- Password recovery via SMS OTP (`/accounts/password-reset/`)

## Reporting a vulnerability

1. Do **not** open a public issue with exploit details.
2. Contact the project maintainer privately (ops/admin channel) with:
   - affected URL/endpoint
   - impact summary
   - reproduction steps in a local/staging environment only
3. Allow reasonable time for remediation before any disclosure.

Do not test against production with destructive payloads, automated scanners that create load, or credential stuffing.

## Secure development standards

- Treat all external input as untrusted; validate on the server.
- Use the ORM / parameterized APIs only — no raw SQL string formatting with user input.
- Enforce authentication and object-level authorization (owner/participant/staff) on every sensitive action.
- Prefer Django templates auto-escaping; never pipe untrusted data through `|safe` / `mark_safe` / `innerHTML`.
- Uploads: allowlisted raster types only (JPG/PNG/WEBP); reject SVG uploads for logos.
- Secrets live in environment variables / secret store — never in git, templates, or frontend JS.
- Production must use `config.settings.production` (`DEBUG=False`, PostgreSQL, Zarinpal, strong `SECRET_KEY`).
- Local CLI defaults to `config.settings.development` via `manage.py`; WSGI/ASGI default to production.
- Password hashing prefers Argon2id (with PBKDF2 fallbacks for legacy hashes).
- Login/register and SMS OTP request/verify are rate-limited; do not remove throttles without a replacement.
- Order/payment status changes go through panel/order services — not free-form Admin edits.
- Add/adjust tests when changing authz, payments, uploads, messaging, CSP, or OTP flows.

## Panel RBAC (fine-grained)

Staff (`is_staff`) can open the panel, but sensitive actions require explicit Django permissions on `panel.PanelCapability`:

| Permission | Codename | Guards |
|---|---|---|
| Refund orders | `panel.refund_orders` | Order refund action |
| Export reports | `panel.export_reports` | CSV/Excel sales export |
| Re-verify payments | `panel.reverify_payments` | Gateway re-query |
| Manage users | `panel.manage_users` | Role / active toggles for non-staff users |

Superusers bypass capability checks. Regular staff do **not** receive these permissions automatically. Grant only via Django admin/groups after explicit approval. Capability denials return HTTP 403. Sensitive actions write `AuditLog` entries.

## Content-Security-Policy

- Middleware: `apps.core.csp.ContentSecurityPolicyMiddleware`
- Default mode: **Enforced** (`CSP_ENFORCE=True`)
- Scripts use per-request nonces (`csp_nonce` in templates), including JSON-LD
- `object-src 'none'`, `frame-ancestors 'none'`, `base-uri 'self'`
- Inline styles still allowed (`style-src 'unsafe-inline'`) until chart/CSS variables are migrated
- Extra image CDNs via `CSP_IMG_SRC_EXTRA`
- Set `CSP_ENFORCE=False` only for temporary report-only debugging

## SMS OTP password recovery

Flow: request → verify OTP → set new password.

- Cryptographically random 6-digit codes (`secrets`)
- HMAC-SHA256 digests in cache (never plaintext OTP at rest)
- TTL 5 minutes; max 5 verify attempts; per-phone and per-IP request limits
- Previous OTP invalidated on new issue / success / brute-force lockout
- Generic success message (no user enumeration)
- OTP never logged or returned in HTTP responses
- Successful reset flushes Django sessions for that user
- SMS via pluggable backend (`SMS_BACKEND`); default `NullSmsBackend` fails closed
- Configure `SMS_API_URL`, `SMS_API_KEY`, `SMS_SENDER` for `HttpSmsBackend`
- No OTP bypass exists in development or production

## Dependencies and SCA

- Direct pins: `requirements.txt` (ranged, compatible with Django 5.2)
- Reproducible lock: `requirements.lock` (commit this file)
- Dev/SCA extras: `requirements-dev.txt` (`pip-audit`)
- CI (`.github/workflows/ci.yml`) runs `pip-audit -r requirements.lock --strict` and the Django test suite
- Dependabot: `.github/dependabot.yml` (weekly pip)

Update procedure is documented in `docs/DEPLOYMENT.md`. Document any reviewed `pip-audit` exceptions in this file before merging.

## Production Django hardening

See `docs/DEPLOYMENT.md`. Highlights:

- `DEBUG=False`, secure cookies, HSTS (preload opt-in), `X_FRAME_OPTIONS=DENY`, nosniff
- `ALLOWED_HOSTS` must be explicit (no `*`)
- `SECRET_KEY` required and rejected when weak/placeholder
- `USE_X_FORWARDED_PROTO` only behind a trusted reverse proxy
- Entrypoints: WSGI/ASGI → `config.settings.production`

## Checklist before merging changes

- [ ] Authn/authz correct for the new/changed endpoint (including panel capabilities)
- [ ] No new XSS sink (`innerHTML`, unescaped HTML, unsafe SVG, inline event handlers)
- [ ] No new secret or debug leak
- [ ] Uploads validated if accepting files
- [ ] CSRF preserved on state-changing views
- [ ] Rate limits considered for abuse-prone endpoints (auth, OTP, chat)
- [ ] CSP nonce preserved on new `<script>` tags; no new inline scripts
- [ ] Dependencies reviewed (`pip-audit`) when adding packages; lockfile updated
- [ ] Relevant tests pass

## Operational requirements

- TLS terminated at a trusted reverse proxy; enable `USE_X_FORWARDED_PROTO` only then
- Media served by nginx (not Django) with `nosniff` + restrictive CSP for `/media/`
- Rotate credentials if exposure is suspected
- Keep `seed_demo` / shared demo passwords out of production databases
- Do not grant sensitive panel permissions or rotate production secrets without maintainer approval

## Progressive Web App

- Manifest: `/manifest.webmanifest` (dynamic, hashed icon URLs in production); service worker: `/sw.js` (dynamic, root scope)
- Production static files use `CompressedManifestStaticFilesStorage` (content-hashed filenames via WhiteNoise)
- `CACHE_VERSION` / PRECACHE are derived from real static URLs so deploys invalidate old caches automatically
- Updates wait for user confirmation (Persian toast); activation is deferred on cart/checkout/payment routes
- Registration is gated by `PWA_ENABLED` (default `True`); browsers require HTTPS outside localhost
- Service worker caches only the public shell/static assets and `/offline/`; it skips `/accounts/`, `/orders/`, `/messages/`, `/panel/`, `/admin/`, `/api/`, `/ws/`, `/phones/favorites/`, and `/media/`
- HTML navigations are network-only (no caching of personalized pages)

## Known residual / external dependencies

- SMS provider credentials must be configured before password reset SMS delivery works
- CSP is enforced by default (`CSP_ENFORCE=True`); use report-only only for temporary debugging
- Granting `panel.*` capabilities to existing staff users requires explicit approval
- Production PWA installability requires HTTPS + valid icons/manifest (already shipped)

## Remediated findings (2026-05 white-hat audit)

- JSON-LD embedding escapes `<`/`>`/`&` and applies CSP nonce (`json_ld` tag / `json_ld_dumps`)
- `CSRF_COOKIE_HTTPONLY=True` (no frontend JS depends on reading the CSRF cookie)
- Destructive confirms use `data-confirm` + external JS instead of inline `onsubmit`
- Non-superuser `toggle_staff` returns `403 PermissionDenied` consistently with other capability denials
