# BENQ — Comprehensive Project Audit & Status Report

> **Persian version (نسخهٔ فارسی):** [`PROJECT_STATUS_REPORT.md`](PROJECT_STATUS_REPORT.md)

| | |
|---|---|
| **Date** | 2026-12-03 |
| **Auditor role** | Senior Software Architect / Technical Lead / PM (automated code audit) |
| **Scope** | Entire repository at `c:\Users\ahb\Desktop\BENQ` — frontend, backend, APIs, database, auth, integrations, panel, tests, deployment artifacts |
| **Method** | Full codebase inspection (137 Python files, 49 templates), configuration review, live database inspection, and execution of the complete automated test suite. **No source code was modified during this audit.** |
| **Version control** | ⚠️ The project directory is **not a Git repository** (`git` metadata absent). There is no commit history to audit. |

### Evidence executed during this audit (actually run, not just inspected)

| Check | Command | Result |
|---|---|---|
| Full test suite | `python manage.py test` | **180 tests found, OK** (executed 2026-12-03, ~180 s) |
| Panel + orders suites | `python manage.py test apps.panel apps.orders` | 132 tests, OK |
| Panel suite alone | `python manage.py test apps.panel` | 76 tests, OK |
| Django system check | `python manage.py check` | No issues (0 silenced) |
| Migration sync | `python manage.py makemigrations --check --dry-run` | "No changes detected" — models and migrations are in sync |
| Runtime configuration | via Django settings (booleans only, no secrets read) | `DEBUG=True`, SQLite, `PAYMENT_GATEWAY=sandbox`, ZarinPal merchant ID **not set**, `REDIS_URL` not set (LocMem cache + in-memory channel layer) |

Items that could **not** be verified are explicitly labelled **Unknown / Needs Verification** throughout.

---

## 1. Executive Summary

### What is this project?

**BENQ** is a Persian-language (RTL) online marketplace for **buying and selling used mobile phones**, mixing individual sellers and mobile shops. It is a server-rendered Django 5.2 monolith with:

- a public storefront (listings, search/filter, shops, favorites, messaging, cart, checkout, payment),
- a buyer/seller account system based on mobile-phone login,
- a complete custom management panel at `/panel/` (separate from Django Admin) with dashboard analytics, Jalali (Persian calendar) sales reports, and an append-only audit log.

### What problem does it solve?

It provides a focused vertical marketplace for second-hand phones: each listing is one unique physical phone (with condition, battery health, repair/registry status), buyers can chat with sellers, reserve a phone through checkout, pay via a payment gateway, and track shipping; staff can moderate listings, shops, reviews, coupons, banners and orders from one panel.

### Main features (verified in code)

Phone+password authentication, listing CRUD with validated image uploads, brands/shops, search & filtering, favorites, real-time buyer↔seller messaging (WebSocket + HTTP fallback), cart with single-unit reservation semantics, checkout with discount coupons, payment flow (sandbox simulator + ZarinPal adapter), order lifecycle with shipping workflow and history, seller ratings tied to paid orders, and a full staff panel (dashboard with charts, products, inventory, orders, users/shops, payments, coupons, reviews, banners/site texts, daily/monthly/yearly Jalali reports with CSV/Excel export, audit log).

### Current development status

- Feature development for the local MVP is **essentially complete**; the README's own stage table marks stages 1–6 done and stage 7 ("testing, bug fixing, release preparation") in progress (`README.md` stage table).
- The app **runs only as a local development server** (Django `runserver`, SQLite, sandbox payment gateway). It has **never been deployed**: production settings, Docker Compose (PostgreSQL/Redis) and an example nginx config exist but are **unexercised (Unknown / Needs Verification)**.
- The development database currently contains demo + explicitly-marked test data (38 of 50 orders are `TESTDATA-1405` seed rows), so current DB content is **not production-clean**.

### Maturity & estimated completion

- **Product (local MVP) maturity: ~85%.** Core buying/selling/panel workflows are implemented end-to-end and covered by 180 passing tests.
- **Production readiness: ~35%.** No deployment has been performed or verified, no CI, no version control, no monitoring/backups, real payment gateway never verified live.
- **Overall project completion: ~71%** (weighted; see §11; revised from 72% by the independent audit in §15).

### Biggest risks and blockers

1. **No Git repository** — no version control, no history, no rollback. (HIGH)
2. **Real payments unverified** — ZarinPal adapter is unit-tested only with mocked HTTP; merchant ID is not configured; only the local sandbox simulator has ever run. (HIGH)
3. **Deployment never exercised** — production settings/PostgreSQL/Redis/nginx path is written but untested; `config/wsgi.py:5` and `config/asgi.py:5` default to the *development* settings module, so a careless deploy ships `DEBUG=True`. (HIGH)
4. **Django Admin bypass** — `/admin/` is enabled and `OrderAdmin` allows inline status edits (`apps/orders/admin.py`, `list_editable = ("status",)`) that bypass the order state machine in `apps/orders/services.py`. (MEDIUM)
5. **No brute-force protection on login** and no OTP/SMS (password-only phone auth). (MEDIUM)
6. **Dev database polluted with demo/test data** and multiple stray DB backup files in the project root. (MEDIUM)

---

## 2. Project Architecture

### 2.1 Technology stack

| Layer | Technology | Evidence |
|---|---|---|
| Backend | Django 5.2 (Python 3.12), server-rendered templates | `requirements.txt`: `Django>=5.2,<6` |
| API | Django REST Framework 3.15+ (one read-only public endpoint) | `apps/catalog/api.py`, `config/settings/base.py:148-160` |
| Real-time | Django Channels 4 + Daphne (ASGI), Redis channel layer in prod / in-memory in dev | `config/asgi.py`, `config/settings/base.py:124-146` |
| Frontend | Django templates (Persian RTL), hand-written CSS (`static/css/benq.css` 38 KB, `panel.css` 30 KB), vanilla JS (`main.js`, `chat.js`, `panel.js`) — **no build system, no framework** | `templates/` (49 files), `static/` |
| Database | SQLite in development; PostgreSQL 16 via `DATABASE_URL` in production (never exercised) | `config/settings/base.py:103-113`, `docker-compose.yml` |
| Cache / queue | LocMem cache (dev) or Redis (prod); **no task queue** (no Celery) | `config/settings/base.py:124-146`; no `celery` references anywhere |
| Payments | Custom adapter: local sandbox simulator + ZarinPal v4 REST (urllib, no SDK) | `apps/orders/payments.py` |
| Reports | `jdatetime` Jalali calendar; CSV (`csv`) and styled Excel (`openpyxl`) export | `apps/panel/reports.py` |
| Images | Pillow validation (format/size/dimensions) | `apps/catalog/validators.py` |
| Infra (prepared, unused) | Docker Compose (PostgreSQL + Redis, localhost-bound), example nginx config, WhiteNoise | `docker-compose.yml`, `deploy/nginx.conf`, `config/settings/production.py:16-18` |

### 2.2 Project structure

```
BENQ/
├── apps/
│   ├── accounts/   # custom User (phone login), register/profile/seller onboarding
│   ├── catalog/    # Brand, Listing, ListingImage, Favorite; public API; slug logic
│   ├── shops/      # Shop model + public shop pages + owner edit
│   ├── messaging/  # Conversation/Message + Channels consumer (WebSocket)
│   ├── orders/     # CartItem, Coupon, Order, OrderItem, Payment, ShippingEvent, SellerReview; checkout/payment services
│   ├── content/    # Banner, SiteText (panel-editable site content)
│   ├── panel/      # staff panel: stats, Jalali reports, audit log, 38 routes
│   └── core/       # home page, context processors, template tags (fa_price, ago...)
├── config/         # urls, wsgi/asgi, settings/{base,development,production}
├── templates/      # 49 templates (public site + panel + partials)
├── static/         # CSS/JS/fonts (Vazirmatn), brand SVGs
├── deploy/         # nginx.conf (example only)
├── scripts/        # one-off data scripts (Digikala scraping/enrichment) — utilities, not runtime
├── media/, staticfiles/, db.sqlite3 (dev data)
└── docker-compose.yml, requirements.txt, README.md, .env.example
```

Code size (measured): **137 Python files / ~8,200 LOC** (excluding migrations: ~10,900 with them), 49 templates / ~2,530 lines, CSS ~1,820 lines, JS ~460 lines.

### 2.3 Main modules and responsibilities

| Module | Responsibility | Key files |
|---|---|---|
| `accounts` | Custom user (`USERNAME_FIELD = "phone"`, `apps/accounts/models.py:49`), roles (buyer/personal/shop), registration, profile, become-seller | `models.py`, `views.py`, `forms.py`, `phone.py`, `validators.py` |
| `catalog` | Listings (one unique phone each), brands, images, favorites, BENQ slug/code generation (`bq-000123-brand-model…`), public read-only API | `models.py`, `views.py`, `api.py`, `slugs.py`, `images.py` |
| `shops` | Shop profiles, approval workflow (pending/approved/…), public shop pages | `models.py`, `views.py` |
| `messaging` | Buyer↔seller conversations; WebSocket consumer with participant checks; HTTP fallback | `consumers.py`, `views.py`, `routing.py` |
| `orders` | Cart, coupons, checkout with stock reservation, payment start/callback/finalization, shipping workflow, seller reviews | `services.py` (state machine), `payments.py` (gateways), `views.py`, `models.py` |
| `content` | Homepage banners + editable site texts, cache-invalidation signals | `models.py`, `signals.py`, `texts.py` |
| `panel` | Staff-only management panel: dashboard stats/charts, CRUD for all domains, Jalali reports (CSV/XLSX), audit logging | `stats.py`, `reports.py`, `permissions.py`, `audit.py`, `views/*` (12 modules), 38 URL routes |
| `core` | Home page aggregation, shared template tags/context processors, 404 handler | `views.py`, `templatetags/benq.py` |

### 2.4 Application architecture and data flow

Classic Django MVT monolith, server-rendered. The critical write-path (money) is:

1. **Cart** (`apps/orders/views.py:57` `cart_add`) → `services.add_to_cart` rejects own/reserved/unavailable listings; stale pending orders are lazily expired (`services.release_stale_orders`, `apps/orders/services.py:77-83`).
2. **Checkout** (`services.checkout`, `services.py:109-160`) runs in one transaction, locks listing rows `select_for_update`, re-validates availability, optionally locks & validates a coupon (`apply_coupon`, with a 10-failures/hour per-user cache throttle), creates `Order(PENDING_PAYMENT)` + `OrderItem` snapshots, clears cart items.
3. **Payment start** (`services.start_payment`, `services.py:163-176`) creates a `Payment` row with the gateway authority; browser is redirected to the gateway.
4. **Callback** (`apps/orders/views.py:174-201`, login-required) → `services.complete_payment` (`services.py:213-257`): idempotent, verifies **with the stored amount** server-side, marks listings `SOLD`, moves order to `PAID` (+`paid_at`), or to `CONFLICT` if the item was taken meanwhile (money captured → manual refund path).
5. **Fulfilment**: panel-only shipping workflow (`services.update_shipping`, `services.py:305-330`) writes `ShippingEvent` history; refund is **record-only** in BENQ (`services.refund_order`, `services.py:278-302`) — actual money return happens in the gateway's own panel (documented behavior).
6. **Reporting** counts revenue **only** from `PAID` orders by `paid_at`; refunded amounts are reported separately (`apps/panel/reports.py`, `apps/panel/stats.py`).

### 2.5 API architecture and integrations

- **Public REST API (internal)**: exactly one resource — `GET /api/listings/` and `GET /api/listings/<slug>/` (read-only `ListingViewSet`, `apps/catalog/api.py:42-45`), session auth, pagination 12, anon/user throttles 60/120 per minute (`config/settings/base.py:148-160`). No filters/search parameters, no write endpoints, no token auth. Nothing else in the product uses the API; the storefront is fully server-rendered.
- **Payment gateway (external)**: ZarinPal v4 adapter implemented (`apps/orders/payments.py:61-117`) with amount conversion تومان→ریال, 15 s timeout, env-only merchant ID. **Never called live** (see §7).
- **Sandbox gateway (internal simulator)**: `apps/orders/payments.py:42-58` + `sandbox_pay` view guarded to 404 unless `PAYMENT_GATEWAY=sandbox` (`apps/orders/views.py:206-209`).
- **No SMS provider, no e-mail service, no push/notification channel, no analytics, no error monitoring** anywhere in the codebase (zero `notific*` references in app code).

### 2.6 Authentication and authorization architecture

- **Users**: `accounts.User` (AbstractUser, `USERNAME_FIELD="phone"`), Persian password validators (min length 8), phone normalization (`apps/accounts/phone.py`). Password-based registration/login; **no OTP**.
- **Roles**: `User.Role` (buyer/personal/shop) controls seller onboarding; `is_staff` gates the panel; `is_superuser` additionally gates staff-role changes (enforced inline in `apps/panel/views/users.py:100-103`, 66-71).
- **Panel guard** (`apps/panel/permissions.py:9-26`): anonymous → login redirect; authenticated non-staff → **404** (panel existence hidden); all panel responses get `never_cache` + `X-Robots-Tag: noindex`. All mutations are POST + CSRF; `next` redirect targets are validated. Staff cannot modify themselves/superusers/other staff (non-superuser), and users are only deactivated, never deleted, from the panel.
- **WebSocket auth**: consumer closes with 4401 (unauthenticated) / 4403 (non-participant) and marks messages read only for participants (`apps/messaging/consumers.py:15-29`).
- **Django Admin** remains enabled at `/admin/` as a secondary back office (see risk in §6).

### 2.7 Database schema and relationships (summary)

18 application models: `User`, `Brand`, `Listing`, `ListingImage`, `Favorite`, `Shop`, `Conversation`, `Message`, `CartItem`, `Coupon`, `Order`, `OrderItem`, `ShippingEvent`, `Payment`, `SellerReview`, `Banner`, `SiteText`, `AuditLog`. Full audit in §9.

### 2.8 Third-party services and dependencies

Runtime deps (`requirements.txt`): Django, django-environ, Pillow, psycopg (PostgreSQL), DRF, Channels + channels-redis, Daphne, WhiteNoise, redis, jdatetime, openpyxl. **Declared but currently unused at runtime in dev**: psycopg, redis, channels-redis (only used when `DATABASE_URL`/`REDIS_URL` are set). No dependency lock/pin file (loose `>=,<` ranges), no `pip-tools`/hashes.

---

## 3. Completed Features

Status key: **COMPLETE** = full workflow implemented in code *and* verified (tests executed and/or live-traced). Testing column states what was actually executed in this audit (full suite: **180 tests OK**).

| # | Feature | Description | Key files | Backend | Frontend | DB | Testing | Overall |
|---|---|---|---|---|---|---|---|---|
| 1 | Phone + password auth | Register/login/logout, display-only profile (no editing), Persian validators, phone as username | `apps/accounts/*` | ✅ | ✅ | ✅ | ⚠️ **No test files in `accounts`** (0 tests); manually exercised (demo admin login used throughout development) | **PARTIALLY COMPLETE** — authentication is complete, but the profile is display-only and there is no password change/recovery (independent audit, §15) |
| 2 | Seller onboarding | `become-seller`, personal vs shop sellers, shop request + staff approval | `apps/accounts/views.py:64`, `apps/shops/*` | ✅ | ✅ | ✅ | ⚠️ No tests in `shops` | **COMPLETE** (workflow) / untested by automation |
| 3 | Listings CRUD | Create/edit/delete/mark-sold with ownership checks; status lifecycle (draft/pending/published/rejected/sold); BENQ slug codes `bq-000123-…` | `apps/catalog/views.py`, `models.py`, `slugs.py` | ✅ | ✅ | ✅ | ✅ catalog 35 tests (incl. 5 slug, dashboard tests) | **COMPLETE** |
| 4 | Listing images | Up to 6 images, Pillow-verified format/size/dimensions, sort order, primary image | `apps/catalog/images.py`, `validators.py`, `models.py:154` | ✅ | ✅ | ✅ | ✅ (within catalog tests) | **COMPLETE** |
| 5 | Browse, search & filters | Listing list with filter application, brand pages data on home | `apps/catalog/views.py:20-80`, `apps/core/views.py` | ✅ | ✅ | ✅ | ✅ | **COMPLETE** |
| 6 | Favorites | Toggle + favorites page, unique(user, listing) | `apps/catalog/models.py:169`, `views.py:119-146` | ✅ | ✅ | ✅ | ✅ 10 tests | **COMPLETE** |
| 7 | Shops directory | Public shop list/detail, owner shop edit, staff approval in panel | `apps/shops/*`, `apps/panel/views/users.py` | ✅ | ✅ | ✅ | ⚠️ No tests in `shops` | **COMPLETE** (workflow) / untested by automation |
| 8 | Messaging | Conversations per listing, inbox with unread badges, WebSocket real-time + HTTP POST fallback, participant-only access | `apps/messaging/*`, `static/js/chat.js` | ✅ | ✅ | ✅ | ✅ 13 tests | **COMPLETE** |
| 9 | Cart | Single-unit cart, own-listing and reservation guards, stale-order release | `apps/orders/views.py:39-74`, `services.py:85-107` | ✅ | ✅ | ✅ | ✅ (orders 56 tests) | **COMPLETE** |
| 10 | Checkout + coupons | Transactional checkout, row locking, percent/fixed coupons with caps, min total, windows, usage/per-user limits, 1000-تومان payable floor, failure throttling | `apps/orders/services.py:47-160`, `models.py:59-129` | ✅ | ✅ (coupon field at checkout) | ✅ | ✅ | **COMPLETE** |
| 11 | Payments — sandbox | Local simulator gateway (request/outcome/verify via cache), dev-only page | `apps/orders/payments.py:42-58`, `views.py:204-221` | ✅ | ✅ | ✅ | ✅ | **COMPLETE** |
| 12 | Payments — ZarinPal | v4 request/verify adapter, ریال conversion, env merchant ID, stored-amount verification, idempotent callback, conflict handling | `apps/orders/payments.py:61-117`, `services.py:213-257` | ✅ code | ✅ redirect flow | ✅ | ⚠️ Unit tests **mock** `_post_json` only (`apps/orders/tests.py:285-316`); **live gateway never called; merchant ID not configured** | **PARTIALLY COMPLETE — NOT VERIFIED live** |
| 13 | Order lifecycle | pending_payment → paid/expired/canceled/conflict/refunded; lazy expiry of stale pending orders | `apps/orders/models.py:132-145`, `services.py` | ✅ | ✅ buyer order list/detail | ✅ | ✅ | **COMPLETE** (expiry is lazy — see §4) |
| 14 | Shipping workflow | pending→processing→shipped→delivered/returned, tracking code, timestamps, full `ShippingEvent` history (panel-driven) | `services.py:305-330`, `models.py:210-233`, panel order views | ✅ | ✅ (buyer sees status) | ✅ | ✅ | **COMPLETE** |
| 15 | Refund (record-only) | Staff records refund (+optional relist); money returned via gateway panel — by documented design | `services.py:278-302` | ✅ | ✅ panel | ✅ | ✅ | **COMPLETE** (as designed; no gateway refund API) |
| 16 | Seller reviews | One 1–5★ review per buyer/seller per paid order; averages on listing/shop pages; staff moderation | `apps/orders/reviews.py`, `models.py:291+`, panel reviews | ✅ | ✅ | ✅ | ✅ 26 tests | **COMPLETE** |
| 17 | Panel dashboard | KPI cards with deltas, attention queue, daily/weekly/monthly charts, order pipeline & inventory stat rows, finance summary, top models/brands/sellers, recent activity (audit-derived), dual theme | `apps/panel/stats.py`, `templates/panel/dashboard.html`, `static/js/panel.js` | ✅ | ✅ | n/a | ✅ 6 dashboard tests + suite | **COMPLETE** (one finance-scope bug found in this project's testing and fixed 2026-12-03, verified live) |
| 18 | Panel management sections | Products+images, inventory (single/bulk price & status), orders+shipping actions, users/shops, payments (+gateway re-verify), coupons, reviews moderation, banners, site texts — all POST+CSRF, audited | `apps/panel/views/*`, 38 routes in `apps/panel/urls.py` | ✅ | ✅ | ✅ | ✅ (within 76 panel tests) | **COMPLETE** |
| 19 | Sales reports | Daily (one Jalali month), monthly (year), yearly (5 years); orders/items/gross/discount/net/refunded; CSV (BOM) + styled RTL Excel export; audit-logged exports | `apps/panel/reports.py`, `views/reports.py` | ✅ | ✅ | n/a | ✅ | **COMPLETE** |
| 20 | Audit log | Append-only staff action log (actor snapshot, action, target, IP from `REMOTE_ADDR` only) | `apps/panel/models.py:5`, `audit.py`, read-only Django Admin registration (`apps/panel/admin.py`) | ✅ | ✅ panel list | ✅ | ✅ | **COMPLETE** (immutability enforced at admin/UI level, not DB level — §6) |
| 21 | Banners & site texts | Panel-editable homepage banners (placement, scheduling via queryset `live`) and site texts (plain text, no HTML execution), context processors | `apps/content/*`, `apps/core/context_processors.py` | ✅ | ✅ | ✅ | ⚠️ No tests in `content` | **COMPLETE** (workflow) / untested by automation |
| 22 | Public REST API | Read-only listings list/detail with pagination + throttling | `apps/catalog/api.py` | ✅ | n/a (no consumer in UI) | ✅ | ⚠️ No API tests found | **PARTIALLY COMPLETE** (functional but minimal; see §7) |
| 23 | Seed/demo tooling | `seed_demo`, `seed_reviews`, `seed_test_orders` (all DEBUG-guarded, marked, removable) | `apps/*/management/commands/` | ✅ | n/a | ✅ | n/a | **COMPLETE** (dev tooling) |

---

## 4. Incomplete Features

| # | Feature | Already implemented | Missing / gap | Files | Remaining work (est.) |
|---|---|---|---|---|---|
| 1 | **ZarinPal live payments** | Full adapter, callback verification, conflict path, unit tests with mocked HTTP | Merchant ID, live/sandbox-gateway end-to-end run, real callback through public `SITE_URL`, refund-at-gateway operating procedure test | `apps/orders/payments.py:61-117`, settings `PAYMENT_GATEWAY` | **0.5–1 day** once a merchant account + public URL exist (external dependency) |
| 2 | **Pending-order expiry** | `release_stale_orders()` expires unpaid orders past TTL | Runs **only lazily** when someone adds to cart / checks out / retries payment (`services.py:101,111,181`). No cron/Celery/scheduled job exists, so listings can sit "reserved" indefinitely if nobody triggers it | `apps/orders/services.py:77-83` | **2–4 h** (management command + cron/systemd timer, or Celery beat if introduced) |
| 3 | **Production deployment** | `production.py` hardened settings, Docker Compose for PG/Redis, example nginx, WhiteNoise | Never executed: no server, no TLS block (only comments in `deploy/nginx.conf`), no process manager unit, `DJANGO_SETTINGS_MODULE` defaults to development in `wsgi.py:5`/`asgi.py:5`, PostgreSQL migration path unverified, `collectstatic` unverified | `config/settings/production.py`, `docker-compose.yml`, `deploy/nginx.conf` | **2–4 days** incl. verification (see Phase 4) |
| 4 | **Notifications** | Nothing (zero code references) | No model, no panel bell, no SMS/e-mail on new order/payment; staff must poll the panel | (absent) `apps/panel/*`, `apps/orders/*` | **3–5 days** (model + triggers + panel UI; SMS provider extra) |
| 5 | **Panel global search** | Per-section filters exist | No cross-entity topbar search | `templates/panel/base.html`, `apps/panel/views/` | **1–2 days** |
| 6 | **Dashboard period filter** | Fixed periods (today/month/year, fixed chart ranges) | No selectable date-range filter like commercial dashboards | `apps/panel/stats.py`, dashboard template | **1 day** |
| 7 | **Granular panel RBAC** | Binary staff gate + superuser-only staff-toggle | All staff have equal power over orders/products/users; `superuser_required` decorator exists but is **never used** (0 usages in `apps/panel/views/`) | `apps/panel/permissions.py:29-31` | **2–4 days** (roles/permissions design + enforcement + tests) |
| 8 | **Theme persistence per account** | Panel light/dark themes persisted in browser `localStorage` | Not stored server-side; choice doesn't follow the account across devices | `templates/panel/base.html`, `static/js/panel.js` | **0.5–1 day** (needs a user field + migration) |
| 9 | **Coupon entry on cart page** | Coupon applied at checkout only | No coupon field/feedback on the cart page itself | `templates/orders/cart.html`, `apps/orders/views.py:39-54` | **2–3 h** |

---

## 5. Missing Features

### Essential (MVP — needed for a real launch)

| Feature | Why it is needed |
|---|---|
| **Live payment verification (ZarinPal)** | The shop cannot take real money until the gateway runs end-to-end with a real merchant account (§4.1). Currently `PAYMENT_GATEWAY=sandbox`. |
| **Login brute-force throttling** | Phone+password login (`apps/accounts/views.py:13`) has no rate limiting/lockout; phone numbers are enumerable identifiers. |
| **Production deployment + TLS** | No public environment exists at all (§4.3). |
| **Backups & restore procedure** | Single SQLite file (and later a single PG volume) with manual copies only (`db.sqlite3.bak-*` in repo root); no automated backup/restore drill. |
| **Data hygiene for launch** | Dev DB contains demo users (known shared password documented in `seed_demo.py`) and 38 marked test orders; a clean production dataset/seed policy is required. |
| **Password change/recovery & profile editing** | Found missing by the independent audit (§15): the profile is display-only (`apps/accounts/views.py:50-58`, its template has no form), no password change or reset route exists anywhere (search for `password_reset`/`PasswordChange`: zero hits), the registration form collects no e-mail (`apps/accounts/forms.py`), and the panel has no set-password action either (`apps/panel/views/users.py:85-103`). A user who forgets their password is locked out; the only workaround is a superuser via Django Admin. |

### Important

| Feature | Why |
|---|---|
| **OTP / SMS login** | Phone-number accounts without SMS verification allow registering arbitrary numbers; Iranian marketplaces standardly use OTP. No SMS provider integration exists. |
| **Order/payment notifications (staff + buyer)** | New paid orders and conflicts currently require manually opening the panel; conflicts involve captured money and are time-sensitive. |
| **Abuse reporting (گزارش تخلف)** | Listed as not implemented in `README.md`; a marketplace without report/moderation intake is exposed to fraud listings. |
| **Scheduled expiry + housekeeping jobs** | See §4.2; also stale carts/sessions housekeeping. |
| **Error monitoring & structured logging** | Logging is console-only (`config/settings/base.py:162-167`); production errors would be invisible. |

### Nice-to-have

| Feature | Why |
|---|---|
| Panel global search, dashboard period filter | Staff efficiency (§4.5–4.6). |
| Per-account theme persistence | Cross-device UX (§4.8). |
| Image thumbnails/resizing pipeline | Full-size images are served as uploaded (validated ≤5 MB/8000 px, no derivatives) — page weight on mobile. |
| Sitemap/robots/SEO basics | No sitemap or robots handling exists (none found in `config/urls.py` / templates). |
| Coupon field on cart page | Conversion UX (§4.9). |

### Future enhancements

| Feature | Why |
|---|---|
| Phone comparison (مقایسه گوشی‌ها) | Named as not implemented in `README.md`. |
| Paid featured listings / promotions | `Listing.is_featured` exists and is staff-controlled; no self-serve paid promotion flow (`README.md` open items). |
| Multi-gateway payments, gateway refund API | Refund is record-only today by design. |
| Public API expansion (auth'd seller/order APIs, filters) | Only if third-party/mobile clients are planned. |

---

## 6. Bugs and Technical Debt

Severity: **CRITICAL / HIGH / MEDIUM / LOW**. No CRITICAL issue was found in the code as it runs locally.

| # | Issue | Severity | Evidence |
|---|---|---|---|
| 1 | **No version control**: project is not a Git repo; root also holds stray DB copies (`db.sqlite3.bak-20261201`, `db.sqlite3.bak-panel`), a demo export `sample-sales-report.xlsx`, and `qr-lan.png` | **HIGH** | filesystem inspection; `.git` absent |
| 2 | **Deployment footgun**: `DJANGO_SETTINGS_MODULE` defaults to *development* (`DEBUG=True`, dev secret fallback) in `config/wsgi.py:5`, `config/asgi.py:5`, `manage.py`; `DJANGO_ENV` in `.env.example` is read by **nothing** — production settings must be selected explicitly or the deploy ships debug mode | **HIGH** | files cited; zero `DJANGO_ENV` references in code |
| 3 | **ZarinPal unverified live**; merchant ID unset; only mocked-HTTP unit tests | **HIGH** (launch blocker) | `apps/orders/tests.py:285-316`; runtime settings check |
| 4 | **Django Admin order-status bypass**: `list_editable = ("status",)` lets admin users flip order status without the service-layer side effects (listings sold/relist, `paid_at`, conflict rules) | **MEDIUM** | `apps/orders/admin.py` (`OrderAdmin`) |
| 5 | **No login throttling / lockout / OTP**; phone numbers are public identifiers | **MEDIUM** | `apps/accounts/views.py:13-23`; no axes/ratelimit packages in `requirements.txt` |
| 6 | **Coarse panel authorization**: any staff can perform almost every action; `superuser_required` defined but unused; only staff-granting is superuser-gated inline | **MEDIUM** | `apps/panel/permissions.py:29-31`; 0 usages in views; `apps/panel/views/users.py:100-103` |
| 7 | **Lazy pending-order expiry** (no scheduler): reserved stock may never release without traffic | **MEDIUM** | `apps/orders/services.py:77-83, 101, 111, 181`; no Celery/cron anywhere |
| 8 | **AuditLog immutability is UI-level only**: admin registration is read-only, but the model has no `save`/`delete` guard, so ORM/shell access can alter history | **LOW** | `apps/panel/models.py:5-32`, `apps/panel/admin.py` |
| 9 | **No automated tests for `accounts`, `shops`, `core`, `content`** (0 test files) — auth and shop flows rely on manual verification | **MEDIUM** | test-file inventory (§10) |
| 10 | **No coverage tooling, lint, type-check, or CI** (no `pyproject.toml`/ruff/mypy/pre-commit/`.github`) | **MEDIUM** | filesystem inspection; `coverage`/`pytest` not installed |
| 11 | **Dependencies unpinned** (`>=,<` ranges, no lock file); `segno` used for the LAN QR artifact is not in `requirements.txt` (not reproducible) | **LOW** | `requirements.txt` |
| 12 | **N+1-ish query pattern**: dashboard recent-orders template calls `order.items.first` per row (≤8 extra queries); acceptable at current scale, will grow | **LOW** | `templates/panel/dashboard.html` recent orders table; `apps/panel/stats.py:332` |
| 13 | **Full-size image serving**: uploads validated (≤5 MB, ≤8000 px) but no thumbnails/resizing; mobile bandwidth cost | **LOW** | `apps/catalog/validators.py`, `images.py` |
| 14 | **One-off scraping/enrichment scripts** in `scripts/` (Digikala data) are dead utilities with unclear data provenance; they are not part of the runtime but remain in the tree | **LOW** | `scripts/seed_digikala_listings.py`, `fetch_digikala_enrich.py`, etc. |
| 15 | **Payment callback is login-bound**: if the buyer's session is gone when the gateway redirects back, they detour through login (full path incl. query is preserved by Django's login redirect, so it recovers — but it is a fragile UX seam; **partially verified by code reading only**) | **LOW** | `apps/orders/views.py:174-176` (`@login_required` on callback) |
| 16 | **Known bug fixed during testing (2026-12-03), verified live**: panel finance summary/AOV used whole-year totals under a current-month label; corrected to the current-month row | — (closed) | `apps/panel/stats.py:254-258` |
| 17 | **Wider Django Admin bypass (independent-audit finding)**: all 18 application models are registered in Django Admin, and `UserAdmin` exposes `is_superuser`, groups and user permissions as editable (`apps/accounts/admin.py:20-45`); mutations made through Django Admin write **no** `AuditLog` entry (all 29 `log_action` calls live in panel views). Precondition: an admin user holding the change-user permission — but then the panel's "only a superuser grants staff access" rule is circumvented | **MEDIUM** | `apps/accounts/admin.py`, `apps/*/admin.py`, `apps/panel/audit.py` |
| 18 | **Real-time chat requires ASGI (independent-audit clarification)**: under plain `runserver` (WSGI) the WebSocket never connects and chat silently degrades to the HTTP form — functional, but not real-time. The first audit did not state the Daphne requirement explicitly | **LOW** | `config/asgi.py`, `static/js/chat.js:100-107`, `/ws/` block in `deploy/nginx.conf` |

**TODO/FIXME/HACK scan**: no `TODO`, `FIXME`, or `HACK` markers exist anywhere in `apps/` (verified by search). No mocked business logic was found in runtime code — the only "dummy data" is (a) the sandbox payment gateway (explicit dev simulator) and (b) DEBUG-guarded, clearly-marked seed commands.

**Error handling**: generally strong in the money path (typed `CheckoutError`/`CouponError`/`PaymentError`/`OrderActionError`/`PanelError` with safe Persian messages; gateway I/O wrapped with timeouts, `apps/orders/payments.py:106-117`). Weaker spots: no global error-monitoring hook; console logging only.

**Performance/scalability**: DB-aggregated reports (`apps/panel/reports.py:76-79, 258-264`), indexed hot paths (§9), row locking at checkout. Single-process dev server + SQLite + in-memory channel layer are dev-only; the Redis/PostgreSQL path exists but is unproven. No caching of home/listing pages (acceptable at this scale; **Unknown** under real load — no load testing exists).

---

## 7. API and Backend Audit

### 7.1 HTTP surface (all routes traced)

| Area | Routes (prefix) | Auth | Notes |
|---|---|---|---|
| Home | `GET /` | public | Aggregates featured/new listings, brands, banners, approved shops (`apps/core/views.py`) |
| Accounts | `/accounts/register|login|logout|profile|become-seller/` | mixed | Session auth; login is Django `LoginView` with phone form |
| Catalog | `/phones/` list, `new/`, `mine/`, `favorites/`, `<slug>/` detail + `edit/delete/sold/favorite/` POST actions | public read; login for writes | Ownership enforced in views; `_visible_listing` hides non-public from non-owners |
| Shops | `/shops/`, `mine/`, `<slug>/` | public read; login for edit | Only approved shops public |
| Messaging | `/messages/`, `start/<slug>/`, `<pk>/` + WS `ws/messages/<pk>/` | login | Participant checks in both HTTP views and consumer |
| Orders | `/orders/cart…`, `checkout/`, `sales/`, `payment/callback/`, `payment/sandbox/<authority>/`, `<number>/…` incl. `pay/`, `review/<seller_id>/` | login | Callback verifies server-side with stored amount (`services.py:225-227`) |
| Panel | 38 routes under `/panel/` (dashboard, products, inventory, orders, users, shops, payments, coupons, reviews, banners, texts, reports + CSV/XLSX export, audit) | staff (404 for non-staff) | All mutations POST+CSRF; exports audit-logged |
| Django Admin | `/admin/` | staff | Secondary back office — see §6.4 |
| REST API | `/api/listings/`, `/api/listings/<slug>/` | public (AllowAny + throttles) | See 7.2 |

### 7.2 REST API detail

- **Endpoints**: `GET /api/listings/` (list, paginated 12), `GET /api/listings/{slug}/` (detail). Read-only `ModelViewSet` on `Listing.objects.public()` (`apps/catalog/api.py:42-45`).
- **Serializer**: slug, brand name, model, storage/RAM, color, condition + labels, battery health, repair/registry labels, price, city, featured, published_at, absolute URL (`api.py:6-39`). No seller contact data exposed — good.
- **Validation/errors**: DRF defaults; no custom error shape. **No query filters** (brand/price/search) on the API although the HTML list has them.
- **Permissions**: `AllowAny` globally (`base.py:149`) — acceptable for this read-only public resource; throttles configured (`base.py:155-159`).
- **Missing**: any authenticated API (accounts, orders, cart), API tests, API versioning, OpenAPI schema. **Unused**: none (the router exposes exactly the two GETs).

### 7.3 Backend business logic

Strong points (traced, not assumed): transactional checkout with `select_for_update` on listings and coupon rows (`services.py:118-138`), reservation semantics (`ACTIVE_ORDER_STATUSES`), idempotent payment finalization with double-check locking (`services.py:229-256`), money-captured-but-sold-out → `CONFLICT` path with staff tooling, record-only refunds with safe relist rules (`services.py:291-301`), shipping state machine with append-only event history, coupon probing resistance (generic errors + failure throttle), report math centralized in `apps/panel/reports.py` and reused by dashboard/CSV/XLSX.

Weak points: lazy expiry (§6.7); refund money movement is manual/out-of-band by design; no background jobs of any kind; `release_stale_orders` uses a bulk `update()` that bypasses per-order signals (acceptable — no order signals exist).

### 7.4 External integrations

| Integration | Status |
|---|---|
| ZarinPal (real) | Code complete, **NOT VERIFIED** live; no merchant ID configured |
| Sandbox gateway | Complete, dev-only, guarded |
| PostgreSQL / Redis | Config paths exist, **NOT VERIFIED** (never connected in this environment) |
| SMS / e-mail / push | **Not implemented** |
| Analytics / monitoring / error tracking | **Not implemented** |

---

## 8. Frontend Audit

- **Pages/routes**: 49 templates covering home, catalog (list/detail/form/mine/favorites), accounts (login/register/profile/become-seller), shops (list/detail/form), messaging (inbox/conversation), orders (cart/checkout/list/detail/sales/sandbox-pay), content-driven home sections, panel (19 templates) and shared partials (header with account dropdown, footer, listing cards, form fields). All routes in §7.1 have corresponding templates — **no orphan routes or placeholder pages found**.
- **UI components**: listing cards, sticky buy-box on detail, account dropdown, panel shell (collapsible sidebar, off-canvas mobile drawer, dual light/dark themes), dashboard charts (CSS bars + sparkline with hover/entrance animations, count-up numbers), stat rows, tables with `.table-wrap` horizontal scroll containment.
- **Forms & validation**: server-side Django forms everywhere (public + panel filter forms + CRUD forms); client-side is limited to small enhancements (password visibility toggle, panel chart tabs, drawer). Persian error messages via custom validators (`apps/accounts/validators.py`, `apps/catalog/validators.py`).
- **Loading/error states**: Django messages framework styled as alerts; custom 404 (`handler404`, `apps/core/views.py`); form-level errors rendered per field (`templates/partials/field.html`). No skeleton/spinner system (server-rendered, acceptable). Empty states exist (`.pn-empty`, empty cart/inbox messages — verified in templates).
- **Responsive**: panel was systematically reworked for mobile (drawer from the right in RTL, scrim, scroll-lock, `min-width:0` grid fixes, table wrappers) and **verified at 360/375/390/414/768 px with zero horizontal overflow across all 18 panel pages** during development; public site CSS is responsive (media queries in `benq.css`). Formal accessibility (a11y) audit: **Unknown / Not Verified** (ARIA attributes are used in panel interactive elements, but no automated a11y run exists).
- **State management**: server-side sessions; cart is DB-backed (`CartItem`), panel theme/sidebar prefs in `localStorage` only. No client state framework (by design).
- **Placeholder/mock content**: none in runtime templates; demo content comes only from seed commands. The floating icon seen in one phone screenshot during development was the phone's own Samsung Assistant menu, not app UI (diagnosed earlier).
- **Broken/incomplete interactions**: coupon entry exists only at checkout (not cart, §4.9); payment callback login-detour seam (§6.15); WebSocket chat degrades to the HTTP form when sockets are unavailable (`static/js/chat.js` close handling + POST view) — **verified in code**.
- **Assets**: self-hosted Vazirmatn fonts, no CDN dependencies; panel assets carry a manual `?v=` cache-buster in `templates/panel/base.html` (currently `20261203b`) — workable but manual (LOW debt).

---

## 9. Database Audit

- **Models (18)**: `accounts.User`; `catalog.Brand/Listing/ListingImage/Favorite`; `shops.Shop`; `messaging.Conversation/Message`; `orders.CartItem/Coupon/Order/OrderItem/ShippingEvent/Payment/SellerReview`; `content.Banner/SiteText`; `panel.AuditLog`.
- **Migrations**: 12 migration files (accounts 1, catalog 4, content 1, messaging 1, orders 3, panel 1, shops 1). `makemigrations --check` → **no changes detected** (schema in sync), executed in this audit.
- **Relationships & integrity**: `Order.buyer` PROTECT; `OrderItem.listing` SET_NULL with title/price/seller **snapshots** (orders stay readable if listings change/vanish); `Payment.order` CASCADE with unique `authority`; `CartItem` unique(user, listing); `Favorite` unique(user, listing); `SellerReview` unique per (order, seller, buyer) (model constraints in `apps/orders/models.py:318-327`); coupon codes unique with validators; listing slug unique with BENQ `bq-` codes generated from PK in-transaction (`apps/catalog/slugs.py`).
- **Indexes**: `Order(status, created_at)`, `Order(status, paid_at)`; `Listing(status, -published_at)`, `(city)`, `(price)`; `AuditLog(action, -created_at)`. Sensible for the query patterns (panel lists, reports).
- **Data integrity rules in code**: min listing price & battery range in `Listing.clean()` (`apps/catalog/models.py:133-143`); payable floor 1000 تومان at coupon application; "listing with a pending order cannot leave published state" guard (`apps/panel/services.py` `ensure_can_leave_published`); users deactivated, never deleted, from the panel (FK safety).
- **Consistency concerns**:
  1. Money totals are denormalized on `Order` (`total`, `discount_amount`); item sums are not re-validated after creation — safe today because items are immutable snapshots, but admin edits (see §6.4) could desync them. (LOW/MEDIUM)
  2. `AuditLog` immutability not enforced at model/DB level (§6.8). (LOW)
  3. Dev DB content: 11 users (incl. demo accounts with a documented shared password), 10 listings, **50 orders of which 38 are marked test data**, 32 payments, 12 reviews, 3 conversations, 5 audit rows (measured in this audit). None of this may go to production as-is. (MEDIUM for launch hygiene)
  4. PostgreSQL behavior (the production engine) is **Unknown / Needs Verification** — all development and tests run on SQLite; e.g. `select_for_update` semantics and case-sensitivity differences are unexercised.
- **Missing fields/relationships**: notifications need a new model (absent by design); per-account panel theme would need a user field (noted, not present); no soft-delete on listings (status-based instead — acceptable).

---

## 10. Testing and Quality Assurance

### Actually executed in this audit

| Suite | Tests | Result |
|---|---|---|
| **Entire project** (`manage.py test`) | **180** | **OK** (~180 s) |
| `apps.panel` + `apps.orders` | 132 | OK |
| `apps.panel` | 76 | OK |
| `manage.py check` / `makemigrations --check` | — | Clean / no changes |

### Test inventory (inspected; counts = `def test_` methods)

| App | Test files | Tests | Coverage of |
|---|---|---|---|
| `apps.panel` | `tests.py` (744 lines) | 76 | dashboard context, panel CRUD, permissions (404/login), reports, exports, audit |
| `apps.orders` | `tests.py`, `test_reviews.py` | 30 + 26 | checkout/coupon/cart, payment callback (gateway HTTP **mocked**), shipping, reviews rules |
| `apps.catalog` | `tests.py`, `test_dashboard.py`, `test_favorites.py`, `test_slugs.py` | 6 + 14 + 10 + 5 | listings, favorites, slugs, seller dashboard bits |
| `apps.messaging` | `tests.py` | 13 | conversations, consumer auth, unread logic |
| `apps.accounts` | — | **0** | ⚠️ registration/login/profile untested |
| `apps.shops` | — | **0** | ⚠️ shop flows untested |
| `apps.core`, `apps.content` | — | **0** | ⚠️ home/banners untested |

- **Integration tests**: the Django test-client suites above double as HTTP-level integration tests (panel + checkout + payment callback flows). **E2E/browser tests: none** (no Selenium/Playwright). **Coverage percentage: Unknown** — `coverage.py`/`pytest` are not installed and there is no coverage config, so a % cannot be stated honestly.
- **Build/lint/type status**: Python project — no build step; `manage.py check` passes. **No linter, formatter, or type checker is configured** (no ruff/flake8/mypy/pyproject), so lint/type status is **Not Applicable / Not Verified**.
- **Failing tests**: none (180/180 pass).
- **Manual verification performed during development** (not automated): full browser passes of storefront + panel on desktop and emulated mobile widths, LAN phone access, QR login path, dashboard animations, Excel export sample opened. These are real but not repeatable in CI (there is no CI).

---

## 11. Project Completion Score

Scores are implementation-evidence based (working code + executed tests), not UI presence. "Verified live" weighs heavily.

| Area | Score | Reasoning |
|---|---|---|
| Frontend | **85%** | Every route has a working template and flow; responsive panel verified at 5 widths; favorites/reviews/messaging/cart all functional. Missing: abuse-report UI, notifications UI, comparison, cart-page coupon field; no automated UI tests. |
| Backend | **90%** | Complete business logic with transactional integrity in the money path, state machines for orders/shipping/listings, coupons, reviews, reports. Missing: background jobs, notifications backend, granular RBAC. |
| Database | **90%** | Schema complete, constrained, indexed, migrations in sync (verified). Docked for: production engine never exercised, launch data hygiene, UI-level-only audit immutability. |
| API integrations | **45%** | Internal REST API is a single read-only resource; the one external integration that matters (ZarinPal) is code-complete but never run live; no SMS/e-mail; PG/Redis paths unverified. |
| Authentication & security | **70%** | Strong panel guard model, CSRF/POST-only mutations, password validators, production settings hardened with fail-fast guards. Docked for: no login throttling/OTP, coarse staff RBAC, Django Admin bypass path, dev-settings default footgun; and per the independent audit (§15): complete absence of password change/recovery (no account-recovery channel at all) and the privilege-escalation path via Django Admin's `UserAdmin` (§6.17). |
| Testing | **70%** | 180 passing tests with deep coverage of orders/panel/catalog/messaging. Docked for: zero tests in accounts/shops/core/content, no E2E, no coverage measurement, no CI. |
| Deployment & infrastructure | **35%** | Compose/nginx/production-settings artifacts exist and are thoughtfully written, but nothing has ever been deployed or verified; no TLS, process supervision, monitoring, backups, CI/CD, or version control. |
| **Overall** | **~71%** | Weighted toward the product's core purpose: the marketplace works end-to-end locally (≈85% product completeness) but is not yet a production system. The gap is concentrated in deployment, live payments, and operational hardening — not in features. (Revised from 72% to 71% by the independent audit in §15; the only score change was Authentication & security 75% → 70% — every other score was re-traced and left unchanged for lack of new evidence against it.) |

---

## 12. Remaining Roadmap

### Phase 1 — Critical Fixes (before anything public)

| # | Task | Priority | Effort | Dependencies | Relevant files | Acceptance criteria |
|---|---|---|---|---|---|---|
| 1.1 | Initialize Git, commit clean tree, add CI running `manage.py test` + `check` | P0 | 0.5 day | none | repo root | Repo exists; CI green on the 180-test suite |
| 1.2 | Close the Django Admin bypasses: drop `list_editable=("status",)` from Order admin; restrict `UserAdmin` (remove editing of `is_superuser`/groups/permissions for non-superusers); decide on unregistering other sensitive models from Django Admin — admin mutations must either be written to `AuditLog` or be impossible (independent-audit finding §6.17) | P0 | 2 h | none | `apps/orders/admin.py`, `apps/accounts/admin.py`, `apps/*/admin.py` | Order status and user privilege level cannot be changed outside the service layer and panel rules; panel flows unaffected; tests pass |
| 1.3 | Kill the dev-settings footgun: select settings via environment in `wsgi.py`/`asgi.py` (fail if unset in production context) | P0 | 2 h | 1.1 | `config/wsgi.py`, `config/asgi.py`, `.env.example` | Starting with production env uses `config.settings.production`; starting without env locally still works for dev |
| 1.4 | Login brute-force throttling (e.g. django-axes or cache-based lockout) on the phone login | P0 | 0.5–1 day | none | `apps/accounts/views.py`, settings | Repeated failed logins are throttled/locked with tests; legit login unaffected |
| 1.5 | Launch data hygiene: fresh production DB (migrations only), strong unique admin credentials, no demo users/test orders | P0 | 2 h | deployment (Phase 4) | seed commands stay dev-only (already DEBUG-guarded) | Production DB contains zero `TESTDATA`/demo rows; demo password exists nowhere |

### Phase 2 — MVP Completion (core product fully functional with real money)

| # | Task | Priority | Effort | Dependencies | Relevant files | Acceptance criteria |
|---|---|---|---|---|---|---|
| 2.1 | ZarinPal live enablement: merchant ID, public `SITE_URL`, end-to-end sandbox-then-live purchase, callback, and a real refund drill (gateway panel) | P0 | 0.5–1 day | merchant account, public URL (4.x) | `apps/orders/payments.py`, `.env` | A real (or gateway-sandbox) payment completes: order PAID, listing SOLD, `ref_id` stored; failed payment leaves order payable; conflict path demonstrated |
| 2.2 | Scheduled pending-order expiry: management command + cron/systemd timer (or Celery beat) running `release_stale_orders` every few minutes | P1 | 2–4 h | none (cron) / Redis (Celery) | `apps/orders/services.py:77-83` | An unpaid order past TTL becomes EXPIRED without any user traffic; its listing purchasable again; covered by a test |
| 2.3 | Tests for `accounts`, `shops`, `core`, `content` (register/login/profile/become-seller/shop approval/home/banners) + API tests | P1 | 1–2 days | 1.1 | `apps/accounts/`, `apps/shops/`, `apps/core/`, `apps/content/`, `apps/catalog/api.py` | New suites pass in CI; auth flows covered incl. negative cases |
| 2.4 | Coverage tooling in CI (fail under agreed threshold) | P2 | 2 h | 1.1, 2.3 | CI config | Coverage report published per run; % known (ends the current "Unknown") |
| 2.5 | Coupon field on cart page (apply/remove with feedback, reusing `apply_coupon`) | P2 | 2–3 h | none | `apps/orders/views.py`, `templates/orders/cart.html` | Discount preview matches checkout math exactly; invalid codes throttled same as checkout |
| 2.6 | **(Added by the independent audit)** Password change for signed-in users + profile editing (name/city) + a staff "set new password" action on the panel user-detail page (written to the audit log), as a bridge until SMS recovery (3.6) | P1 | 0.5–1 day | none (self-service recovery depends on 3.6) | `apps/accounts/views.py`, `templates/accounts/profile.html`, `apps/panel/views/users.py` | User can change password with current-password check and edit their details; staff can set a temporary password for a locked-out user and it lands in `AuditLog`; negative cases (wrong current password, mismatch) covered by tests |

### Phase 3 — Product Improvements

| # | Task | Priority | Effort | Dependencies | Relevant files | Acceptance criteria |
|---|---|---|---|---|---|---|
| 3.1 | Notifications: `Notification` model + creation on paid order/conflict/new message + panel bell with unread count (+ optional SMS later) | P1 | 3–5 days | none (SMS provider extra 1–2 days) | new model in `apps/orders`/`apps/panel`, panel base template | Staff sees unread paid-order/conflict alerts in real time-ish (poll or WS); tests cover creation & read state |
| 3.2 | Abuse reporting for listings (report intake + panel moderation queue) | P1 | 2–3 days | none | catalog + panel | Buyer can report; staff can action/dismiss; audit-logged |
| 3.3 | Panel global search (orders by number/phone, users, listings) | P2 | 1–2 days | none | `apps/panel/views/`, base template | One query finds order/user/listing with links; staff-only; tested |
| 3.4 | Dashboard period filter (custom Jalali range for KPIs/charts) | P2 | 1 day | none | `apps/panel/stats.py`, dashboard | Selecting a range updates all KPI/chart numbers consistently with reports for the same range |
| 3.5 | Granular panel roles (e.g. orders-only, catalog-only staff) | P2 | 2–4 days | design decision | `apps/panel/permissions.py`, all panel views | Role matrix enforced server-side + tests; `superuser_required` used or removed |
| 3.6 | OTP/SMS login (provider integration, code TTL, throttling) | P2 | 3–5 days | SMS provider account | `apps/accounts/*` | OTP login works end-to-end; password login retained or retired by decision; abuse throttles tested |
| 3.7 | Image thumbnails + `loading`/sizes optimization | P3 | 0.5–1 day | none | `apps/catalog/images.py`, templates | List pages serve resized derivatives; visual parity; measurable byte reduction |
| 3.8 | Phone comparison + paid featured promotions | P3 | 3–6 days | product decision; payments (2.1) for paid promo | catalog, orders | Comparison page for 2–3 phones; paid featuring purchasable and expiring — **only if product wants them** |
| 3.9 | Per-account panel theme persistence | P3 | 0.5–1 day | user-field migration | `apps/accounts/models.py`, panel base | Theme follows account across browsers |

### Phase 4 — Production Readiness

| # | Task | Priority | Effort | Dependencies | Relevant files | Acceptance criteria |
|---|---|---|---|---|---|---|
| 4.1 | Real deployment: server, `config.settings.production`, PostgreSQL + Redis via Compose (or managed), Daphne under systemd/supervisor, nginx + TLS (complete the 443 block in `deploy/nginx.conf`) | P0 | 2–3 days | 1.1–1.5 | `deploy/`, `docker-compose.yml`, settings | Site live on HTTPS domain; `DEBUG=False`; static/media served; WebSocket chat works through nginx and is real-time under Daphne/ASGI (under `runserver` it degrades to POST; §6.18); PG data survives restart |
| 4.2 | Verify production data path: migrate SQLite→(fresh) PostgreSQL, run full test suite against PostgreSQL once | P0 | 0.5–1 day | 4.1 | `DATABASE_URL` config | Suite green on PostgreSQL; checkout locking verified under PG |
| 4.3 | Automated backups + restore drill (DB + media), retention policy | P0 | 0.5 day | 4.1 | ops scripts/cron | Restore from backup demonstrated on a scratch instance |
| 4.4 | Monitoring & logging: error tracking (e.g. Sentry), uptime check, log rotation; alert on payment CONFLICT orders | P1 | 0.5–1 day | 4.1 | settings `LOGGING`, panel | Test exception appears in tracker; conflict alert path proven |
| 4.5 | Security pass: `python manage.py check --deploy` clean, headers via nginx, secrets only in env, admin access policy decided (restrict `/admin/` by IP or remove) | P0 | 0.5 day | 4.1 | production settings, nginx | `--deploy` warnings resolved or consciously waived; §6.4 closed |
| 4.6 | Load smoke test (home/list/checkout read paths) and pagination review of panel lists | P2 | 0.5 day | 4.1 | — | Agreed RPS/latency targets met on production-like data volume |
| 4.7 | Dependency pinning/lock + scheduled updates; remove dead `scripts/` utilities or move to a tools repo | P2 | 2 h | 1.1 | `requirements.txt`, `scripts/` | Reproducible install from lock; tree contains only maintained code |

**Realistic remaining effort**: ≈ **2–3 focused weeks** for one developer to reach a safe public launch (Phases 1 + 2 + 4 essentials), plus 2–4 weeks for Phase 3 improvements as prioritized. External waits (ZarinPal merchant approval, SMS provider, server/domain provisioning) are excluded from these estimates.

---

## 13. Final Project Status

1. **What is working right now?**
   The complete marketplace locally: auth, listings+images, search, favorites, shops, real-time messaging, cart, checkout with coupons, sandbox payments end-to-end, order/shipping lifecycle, seller reviews, the entire staff panel (dashboard analytics, all CRUD sections, Jalali reports with CSV/Excel, audit log). 180 automated tests pass; Django checks and migration sync are clean.

2. **What is partially working?**
   ZarinPal payments (code complete, never run live); pending-order expiry (lazy, unscheduled); production configuration (written, never executed); the REST API (one read-only resource, untested); panel authorization (works, but coarse); audit immutability (UI-level only).

3. **What is not working?**
   Nothing in the local feature set was found broken. (The one real bug surfaced by testing — finance summary showing year totals under a month label — was fixed and verified on 2026-12-03.) What "doesn't work" is everything that requires the outside world: real gateway calls, PostgreSQL/Redis, HTTPS serving — none has ever been connected.

4. **What is missing entirely?**
   Git/version control and CI; login throttling; OTP/SMS; notifications (any channel); abuse reporting; panel global search; dashboard period filters; background job scheduling; error monitoring; automated backups; sitemap/SEO basics; phone comparison; paid promotions; tests for accounts/shops/core/content; E2E tests; coverage measurement.

5. **Top 10 next tasks** (in order):
   1. Git init + CI with the test suite (1.1)
   2. Close the Django Admin order-status bypass (1.2)
   3. Fix the settings-selection footgun (1.3)
   4. Login throttling (1.4)
   5. Deploy to a real server with PostgreSQL/Redis/TLS (4.1 + 4.2)
   6. ZarinPal live end-to-end verification incl. refund drill (2.1)
   7. Scheduled pending-order expiry (2.2)
   8. Automated backups + restore drill (4.3)
   9. Auth/shop/home test suites + coverage (2.3 + 2.4)
   10. Notifications for paid/conflict orders (3.1)

6. **Biggest technical risks**: deploying with development settings by accident (DEBUG + dev secret); taking real money through a never-verified gateway path; order-state corruption via Django Admin; losing the single-file dev database (no VCS, manual backups); brute-force attacks on phone+password login once public.

7. **Required before production**: Phase 1 (all), Phase 2 items 2.1–2.2, Phase 4 items 4.1–4.5, plus a clean production dataset (1.5). Nothing else in Phase 3 blocks launch.

8. **Realistic remaining effort**: ~2–3 developer-weeks to a safe launch; Phase 3 adds 2–4 weeks depending on scope chosen (OTP and notifications are the largest items).

9. **Recommended order of implementation**: Phase 1 → Phase 4.1/4.2 (stand up the real environment early; it de-risks everything else) → Phase 2.1 (money) → 2.2 → Phase 4.3–4.5 → Phase 2.3/2.4 → Phase 3 by priority (3.1 notifications and 3.2 abuse reporting first).

---

## 14. Final Prioritized Task Checklist

- [ ] **P0** Git init + CI (tests + `manage.py check`) — §12.1.1
- [ ] **P0** Close the Django Admin bypasses (order status + privilege escalation via `UserAdmin`) — §12.1.2
- [ ] **P0** Environment-driven settings selection (no dev default in wsgi/asgi) — §12.1.3
- [ ] **P0** Login brute-force throttling — §12.1.4
- [ ] **P0** Clean production dataset & credentials policy — §12.1.5
- [ ] **P0** Production deployment: PG + Redis + Daphne + nginx/TLS — §12.4.1
- [ ] **P0** Full test suite verified against PostgreSQL — §12.4.2
- [ ] **P0** ZarinPal live purchase + refund drill — §12.2.1
- [ ] **P0** Automated backups + restore drill — §12.4.3
- [ ] **P0** `check --deploy` security pass; decide `/admin/` exposure — §12.4.5
- [ ] **P1** Scheduled pending-order expiry job — §12.2.2
- [ ] **P1** Tests for accounts/shops/core/content + API — §12.2.3
- [ ] **P1** Password change + profile editing + staff set-password in panel (added by the independent audit) — §12.2.6
- [ ] **P1** Error monitoring + conflict-order alerting — §12.4.4
- [ ] **P1** Staff/buyer notifications (panel bell first) — §12.3.1
- [ ] **P1** Abuse reporting + moderation queue — §12.3.2
- [ ] **P2** Coverage gate in CI — §12.2.4
- [ ] **P2** Coupon field on cart page — §12.2.5
- [ ] **P2** Panel global search — §12.3.3
- [ ] **P2** Dashboard period filter — §12.3.4
- [ ] **P2** Granular panel roles (use or remove `superuser_required`) — §12.3.5
- [ ] **P2** OTP/SMS login — §12.3.6
- [ ] **P2** Load smoke test — §12.4.6
- [ ] **P2** Dependency lock file; prune `scripts/` — §12.4.7
- [ ] **P3** Image thumbnails — §12.3.7
- [ ] **P3** Comparison / paid promotions (if product approves) — §12.3.8
- [ ] **P3** Per-account panel theme persistence — §12.3.9

---

### Appendix A — Verification log (this audit)

- Read in full or traced: `config/settings/{base,development,production}.py`, `config/{urls,wsgi,asgi}.py`, all `apps/*/urls.py`, `apps/orders/{models,services,payments,views}.py`, `apps/panel/{permissions,models,audit,stats,reports}.py` (partial reads where noted), `apps/catalog/{api,images,validators,models,views}.py` (signatures + key bodies), `apps/messaging/consumers.py`, `apps/core/views.py`, `apps/panel/views/users.py` (permission guards), `apps/orders/admin.py`, `apps/panel/admin.py`, `docker-compose.yml`, `deploy/nginx.conf`, `.env.example`, `README.md`, `requirements.txt`.
- Searched: TODO/FIXME/HACK (none), notification references (none), Celery/cron (none), `superuser_required` usages (0 in views), segno (not a dependency), sitemap/robots (absent).
- Executed: full test suite (180 OK), panel suite (76 OK), panel+orders (132 OK), `manage.py check` (clean), `makemigrations --check --dry-run` (no changes), read-only DB content counts, runtime settings booleans (no secret values read or reproduced).
- **Not verified (Unknown)**: live ZarinPal behavior, PostgreSQL/Redis runtime behavior, production deployment, accessibility compliance, load/performance under real traffic, test-coverage percentage (tooling absent).

### Appendix B — Audit scope note

Per instructions, this audit **did not modify, delete, or refactor any project file**. The sole artifacts created are this report and its Persian version, `PROJECT_STATUS_REPORT.md`, as requested in the deliverables. (One pre-audit fix from earlier the same day — the panel finance month-scope correction in `apps/panel/stats.py` — is documented in §6.16; it was made before this audit began, at the project owner's direction, and re-verified here.)

---

## 15. Independent Audit & Verification

This section was written after the main report, acting as an *independent* auditor: the claims of §§1–14 were re-checked against the code with professional scepticism; wherever a claim did not survive tracing, the main text was corrected in place and the correction is recorded here. No application source code was changed during this review; only this report was updated.

### 15.1 Independent review method

- Full test suite re-executed during this review: `python manage.py test` → **180 tests, exit code 0 (OK)**.
- Direct tracing of: `apps/accounts/{views,forms,admin}.py`, `apps/catalog/views.py` (filters & detail), `apps/messaging/{views,models,consumers}.py`, `apps/orders/{views,forms,reviews}.py` and `services.py`, `apps/content/models.py` and the `site_text` tag, `apps/panel/{reports,views/payments,views/users}.py`, `apps/shops/views.py`, `static/js/chat.js`, every `apps/*/admin.py`.
- Machine counts from Django itself (URL resolver and `apps.get_models()`).
- Project-wide searches: `password_reset`/`PasswordChange` (zero hits), `log_action` calls (29, all in panel views), TODO/FIXME/HACK markers in `config` (none).

### 15.2 Claim-by-claim verification of key assertions

| Claim in the first audit | Verification method | Independent verdict |
|---|---|---|
| Registration/login is "COMPLETE" (§3 row 1) | Read `apps/accounts/views.py:27-47` and `RegisterForm`: user creation, pending shop creation for the shop role, automatic sign-in | **Authentication CONFIRMED; status corrected to PARTIALLY COMPLETE** — the profile is display-only (the `profile` view passes no form, `views.py:50-58`) and no password change/recovery exists anywhere |
| Listing search & filters are real | `apps/catalog/views.py:20-79`: `q` across 5 fields + 10 structured filters + sorting + pagination (12) | **CONFIRMED** |
| Real-time messaging + HTTP fallback | Channels consumer with 4401/4403 closes, POST view (`views.py:56-64`), degradation & reconnect in `chat.js:84-113`, unique (listing, buyer) constraint on the model | **CONFIRMED, with one caveat** — real-time requires ASGI (§6.18); a sender's own message is rendered from the group broadcast, so there is no duplication (`chat.js:70-81`) |
| Cart, checkout and coupons work end-to-end; coupon field exists at checkout | Transactional `services.checkout`; `checkout.html:40-41` loops over all form fields (including `coupon_code` in `ShippingForm`); coupon errors are attached to that field (`views.py:92-94`) | **CONFIRMED** |
| 1,000-تومان payable floor | `Coupon.calculate_discount`, `apps/orders/models.py:115-124` | **CONFIRMED** |
| Refund is record-only | `services.refund_order` (`services.py:278-302`) makes no gateway call | **CONFIRMED (by design)** |
| Seller reviews only from paid orders | `apps/orders/reviews.py`; rating summary counts visible reviews only; shown on listing detail and shop pages (`seller_rating_summary` in both) | **CONFIRMED** |
| Daily/monthly/yearly reports are real | `apps/panel/reports.py:120-146`: all three kinds built from the DB-aggregating `_collect` | **CONFIRMED** |
| Audit log is "append-only" | 29 `log_action` calls in panel views; but all 18 application models are registered in Django Admin, and admin-side mutations create no `AuditLog` rows | **WEAKENED** — append-only holds only for the panel path; finding §6.17 and the expansion of task 1.2 follow from this |
| Dashboard numbers are real, not dummy | Behavioural evidence: after seeding 38 marked test orders, every KPI, delta and monthly-report row moved by exactly the seeded amounts, and the finance-scope fix (§6.16) was visible on live data | **CONFIRMED** |
| Banners & site texts are panel-driven | `Banner.live()` on the home page (`apps/core/views.py`) and the `site_text` tag in `base.html`, footer and home templates | **CONFIRMED** |
| API is minimal and read-only | `ListingViewSet` over `Listing.objects.public()` with no write actions | **CONFIRMED** |
| "37 panel routes" and "17 models" | Machine count via Django's resolver and `apps.get_models()` | **BOTH CORRECTED: 38 named panel routes and 18 application models** (§§2.3, 2.7, 3, 7.1) |
| "180 tests passing" | Independently re-executed in this review | **CONFIRMED (exit code 0)** |

### 15.3 Hunt for mocked data, placeholder logic and fake implementations

- **No mocked business logic or fake implementation was found in runtime code.** Every feature marked complete that was traced reaches a real database query and a real business rule (evidence in the table above).
- The only inherently simulated components are the ones the first audit already disclosed: the sandbox payment gateway (`apps/orders/payments.py:42-58`, guarded, development-only) and the DEBUG-guarded, clearly-marked seed commands.
- The gateway unit tests **mock** ZarinPal's HTTP layer (`apps/orders/tests.py:285-316`) — that limitation was disclosed in the first audit and still stands: live payment remains **NOT VERIFIED**.
- One "UI without a backend" case was found and corrected in §3: the profile page (`templates/accounts/profile.html`) has no editing form at all, and its view only displays counters.

### 15.4 Accuracy of the listed bugs and missing features

- All 16 items in §6 were re-matched against the code; none was exaggerated or wrong. Two were extended: the Django Admin bypass is wider than first stated (§6.17) and the ASGI requirement for chat was made explicit (§6.18).
- The missing-feature list in §5 was missing one important item, now added: **password change/recovery and profile editing** (Essential table in §5, task 2.6). Without it, a user who forgets their password depends entirely on manual superuser intervention, because the registration form does not even collect an e-mail address that could serve as a recovery channel.

### 15.5 Claims with insufficient backing (honestly labelled)

| Claim | Backing status |
|---|---|
| "Panel verified at 5 mobile widths with zero horizontal overflow across 18 pages" (§8) | **Not re-executed** in this independent review; only its CSS substrate was confirmed (8 `@media` breakpoints in `static/css/panel.css`). The claim rests on the project's development history, not on this audit's execution — read it as "verified during development" |
| "Excel export sample opened" (§10) | Historical manual verification; not re-executed here. The export code itself (`write_xlsx` and the panel export tests) was confirmed |
| Test-coverage percentage | Still **Unknown** — no coverage tooling is installed; the first audit claimed no number, which is correct |
| Live ZarinPal, PostgreSQL/Redis, deployment | Still **NOT VERIFIED**; no new evidence was available, and the first audit already said so |

### 15.6 Corrected scores

| Area | Before | After | Reason for change / no change |
|---|---|---|---|
| Authentication & security | 75% | **70%** | The complete absence of an account-recovery channel (no password change, no reset, no e-mail/SMS) and the privilege-escalation path via Django Admin's `UserAdmin` (§6.17) were under-weighted in the first score |
| Overall project | 72% | **71%** | Direct consequence of the correction above |
| Frontend 85%, Backend 90%, Database 90%, API integrations 45%, Testing 70%, Deployment 35% | — | **Unchanged** | Re-tracing produced no new evidence against these scores; the profile gap was counted under authentication/backend and deliberately not double-counted against the frontend. The Testing score was re-anchored by the independently re-executed 180 passing tests |

### 15.7 Roadmap tasks added or expanded

- **New task 2.6 (P1)**: user password change + profile editing + staff set-password in the panel (audit-logged).
- **Expanded task 1.2 (P0)**: from "order status in Django Admin" to closing all Django Admin bypasses, including privilege escalation via `UserAdmin`.
- **New acceptance clause in 4.1**: real-time chat must be verified under Daphne/ASGI in the real environment.

### 15.8 Final verdict of the independent auditor

The first audit was, overall, **accurate, conservative and evidence-based**: of the 23 listed features, independent tracing found none to be fake or merely simulated, and only one status ("COMPLETE" for authentication) was downgraded to PARTIALLY COMPLETE. The first audit's errors were of **omission and counting** (37→38 routes, 17→18 models, under-weighted missing password recovery and the Admin bypass), not of exaggeration. With the corrections in this section applied, the figures and statuses in this report are safe to rely on; the only areas where nobody can yet give a definitive verdict remain the ones already labelled: live payments, PostgreSQL/Redis, deployment, and the test-coverage percentage.
