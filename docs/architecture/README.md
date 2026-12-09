# BENQ Architecture Documentation

This directory documents the **current** BENQ architecture as implemented in the repository. Diagrams were generated from inspected source (`apps/`, `config/`, `deploy/`, `docker-compose.yml`), not from a proposed redesign.

## Diagrams

| File | Contents |
|---|---|
| [project-architecture.png](./project-architecture.png) | End-to-end system architecture (clients → nginx → Daphne/Django → data & externals) |
| [database-erd.png](./database-erd.png) | Application ERD grouped by domain (accounts, shops, catalog, messaging, orders, content, panel) |
| [backend-modules.png](./backend-modules.png) | Django apps and observed couplings |
| [authentication-flow.png](./authentication-flow.png) | Register, login, session, password change, SMS OTP reset, panel RBAC |
| [data-flow.png](./data-flow.png) | Primary runtime data flows (browse, listing, checkout, payment, chat, SEO) |

Regenerate after structural changes:

```bash
python docs/architecture/generate_diagrams.py
```

---

## Overall architecture

BENQ is a **Django 5.2 monolith** with:

- **SSR frontend**: Django templates (`templates/`) + static assets (`static/css`, `static/js`)
- **ASGI server**: Daphne via `config.asgi:application` (HTTP + WebSocket)
- **Optional WSGI**: `config.wsgi` (same production settings default)
- **API**: small DRF surface at `/api/listings/` (public read-only)
- **Realtime**: Django Channels consumer at `/ws/messages/<id>/`
- **Staff UI**: SSR panel at `/panel/` plus Django Admin at `/admin/`

There is **no** separate SPA framework, **no** Celery/RQ worker, and **no** microservice split in this repository.

### Request path (HTTP)

1. Browser  
2. nginx (`deploy/nginx.conf`) — static/media locally; proxy `/` and `/ws/` to Daphne  
3. Daphne / Django ASGI  
4. Middleware (Security → CSP → Session → Locale → Common → CSRF → Auth → Messages → XFrame)  
5. URLConf (`config/urls.py` → app urls)  
6. Views / forms / services  
7. Database (ORM), cache, media filesystem, or external HTTP APIs  

### Request path (WebSocket)

1. Browser `chat.js`  
2. nginx `/ws/` upgrade  
3. `AllowedHostsOriginValidator` → `AuthMiddlewareStack` → `ConversationConsumer`  
4. Participant authorization + rate limits → `Message` persistence → channel-layer broadcast  

---

## Django applications

| App | Responsibility |
|---|---|
| `apps.accounts` | Custom `User` (phone login), register/login, password change, SMS OTP reset, throttling |
| `apps.shops` | Seller shops (`Shop` 1:1 `User`), public shop pages, approval status |
| `apps.catalog` | Brands, listings, images, favorites, price history, SEO slugs, DRF listings API |
| `apps.messaging` | Conversations/messages, Channels consumer & routing |
| `apps.orders` | Cart, coupons, checkout services, payments adapters, shipping events, seller reviews |
| `apps.content` | Home banners, editable `SiteText` keys |
| `apps.panel` | Staff management SSR, RBAC capabilities, audit log, sales reports |
| `apps.core` | Home/SEO/sitemaps/robots, CSP middleware helpers, shared context processors |
| `config` | Settings split (`base` / `development` / `production`), root URLconf, ASGI/WSGI |

Cross-cutting: Argon2id password hashing, panel fine-grained permissions, CSP (report-only by default), SEO helpers.

---

## Database structure

### Engine

- **Development default**: SQLite (`db.sqlite3`) when `DATABASE_URL` is empty  
- **Production requirement**: PostgreSQL via `DATABASE_URL` (`config.settings.production`)  
- Local helpers: `docker-compose.yml` runs `postgres:16` and `redis:7` on localhost  

### Application tables (models)

See [database-erd.png](./database-erd.png). Important domains:

**Accounts:** `accounts_user` (+ Django M2M `groups` / `user_permissions`)

**Shops:** `shops_shop` — OneToOne `owner` → User  

**Catalog:** `catalog_brand`, `catalog_listing`, `catalog_listingimage`, `catalog_favorite`, `catalog_listingpricehistory`

**Messaging:** `messaging_conversation`, `messaging_message`

**Orders:** `orders_cartitem`, `orders_coupon`, `orders_order`, `orders_orderitem`, `orders_payment`, `orders_shippingevent`, `orders_sellerreview`

**Content:** `content_banner`, `content_sitetext`

**Panel:** `panel_auditlog`; `PanelCapability` is **unmanaged** (permissions only, no data table)

### Framework tables (also present)

Django also creates auth/session/admin/contenttypes tables (`auth_group`, `auth_permission`, `django_session`, `django_admin_log`, …). They are part of the runtime DB but are not custom domain models.

### Important relationships

- `User` **1—1** `Shop`  
- `User` **1—\*** `Listing` (seller); `Brand` **1—\*** `Listing`; optional `Shop` **1—\*** `Listing`  
- `Listing` **1—\*** images / price history / conversations  
- `User`↔`Listing` favorites via unique `(user, listing)`  
- `Order` **1—\*** `OrderItem` / `Payment` / `ShippingEvent` / reviews  
- Payments store gateway `authority` / `ref_id` only — **no card PAN/CVV**

Password field stores **hashes only** (see security docs). Diagrams never render hash values.

---

## Authentication architecture

1. **Identity**: `accounts.User`, `USERNAME_FIELD = phone`  
2. **Credentials**: Django `set_password` / `check_password`; primary hasher Argon2id  
3. **Session**: cookie session after login/register  
4. **Password recovery**: SMS OTP (HMAC-at-rest in cache) → `set_password` → session flush  
5. **API**: DRF `SessionAuthentication` (same browser session)  
6. **Panel**: `is_staff` gate + explicit `panel.*` capabilities for refund/export/reverify/user-management  
7. **WebSocket**: authenticated user must be conversation participant  

Details: [authentication-flow.png](./authentication-flow.png)

---

## API communication

| Surface | Style | Notes |
|---|---|---|
| Site pages | SSR HTML forms | Primary UX |
| `/api/listings/` | DRF ViewSet | Public list/retrieve |
| `/ws/messages/<id>/` | Channels JSON | Chat |
| `/panel/*` | SSR staff | Capability-checked actions |
| `/admin/` | Django Admin | Superuser/staff with lockdown |

There is no separate public write REST API for orders/auth in the current tree.

---

## External integrations

| Integration | Where | Status |
|---|---|---|
| ZarinPal / sandbox | `apps.orders.payments` | Required non-sandbox in production settings |
| SMS gateway | `apps.accounts.sms.HttpSmsBackend` | Env-configured; default `NullSmsBackend` fails closed |
| Redis | cache + channel layer | Optional via `REDIS_URL` |
| Digikala image CDN | seed/listing URLs | Optional; CSP allowlist via `CSP_IMG_SRC_EXTRA` |

---

## Cache & files

- **Cache**: Redis if `REDIS_URL`, else LocMem — used for login/register/OTP throttles and related short-lived data  
- **Channels**: Redis channel layer if Redis configured, else in-memory  
- **Media**: `MEDIA_ROOT` (`media/`) — listing/brand/banner uploads  
- **Static**: `static/` → `collectstatic` → nginx `/static/` (WhiteNoise inserted in production middleware)  

---

## Deployment architecture

Documented/example pieces in-repo:

- `deploy/nginx.conf` — reverse proxy, static/media, WebSocket upgrade  
- `config.settings.production` — `DEBUG=False`, Postgres, secure cookies, HSTS, etc.  
- `DJANGO_SETTINGS_MODULE=config.settings.production` default in `wsgi.py` / `asgi.py`  
- `docker-compose.yml` — **local** Postgres + Redis only (not a full app image)  
- Process model (documented): `daphne -b 127.0.0.1 -p 8000 config.asgi:application`  

Operational checklist: `docs/DEPLOYMENT.md`, `SECURITY.md`.

---

## Background processing

**None found** beyond:

- Channels WebSocket consumer (async request path)  
- Management commands (`seed_demo`, `seed_reviews`, …) run manually  

Do not assume Celery beat/workers exist unless added later.

---

## How to update these diagrams

1. Change models/URLs/settings as needed in application code.  
2. Re-read the affected modules (do not invent components).  
3. Update `docs/architecture/generate_diagrams.py` boxes/labels to match reality.  
4. Run `python docs/architecture/generate_diagrams.py`.  
5. Adjust this README if app responsibilities or integrations changed.  

Accuracy rules:

- Prefer verified imports, `INSTALLED_APPS`, URL includes, and model `ForeignKey`/`OneToOne`/`UniqueConstraint` definitions.  
- Mark optional/env-dependent pieces (Redis, SMS, ZarinPal live credentials) as configuration-dependent.  
- Never paste secrets, password hashes, OTP codes, or personal user data into diagrams or this file.
