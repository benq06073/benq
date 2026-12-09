"""
Generate architecture PNG diagrams from the verified BENQ codebase structure.
Run:  python docs/architecture/generate_diagrams.py
Does not modify application settings, DB data, or auth configuration.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
W, H = 2400, 1600

# Palette (BENQ-aligned, not purple-default)
BG = (248, 250, 252)
INK = (15, 44, 60)
MUTED = (71, 85, 105)
LINE = (148, 163, 184)
WHITE = (255, 255, 255)
CLIENT = (14, 116, 144)       # cyan-700
EDGE = (15, 44, 60)
DJANGO = (22, 101, 52)        # green-800
STORE = (146, 64, 14)         # amber-800
EXT = (127, 29, 29)           # red-900
SEC = (30, 64, 175)           # blue-800
CACHE = (88, 28, 135)         # violet only for cache accent (small)
PANEL = (55, 65, 81)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def new_canvas(w: int = W, h: int = H) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (w, h), BG)
    return img, ImageDraw.Draw(img)


def rounded(draw: ImageDraw.ImageDraw, box, fill, outline=None, width=2, radius=16):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline or fill, width=width)


def box(
    draw,
    x,
    y,
    w,
    h,
    title: str,
    lines: list[str] | None = None,
    fill=WHITE,
    accent=DJANGO,
    title_size=22,
    body_size=16,
):
    rounded(draw, (x, y, x + w, y + h), fill=fill, outline=accent, width=3, radius=14)
    draw.rectangle((x, y, x + w, y + 10), fill=accent)
    draw.text((x + 16, y + 22), title, fill=INK, font=font(title_size, True))
    ty = y + 54
    for line in lines or []:
        draw.text((x + 16, ty), line, fill=MUTED, font=font(body_size))
        ty += body_size + 6
    return (x + w // 2, y + h)  # bottom center for arrows


def arrow(draw, x1, y1, x2, y2, color=LINE, label: str = ""):
    draw.line((x1, y1, x2, y2), fill=color, width=3)
    # arrow head
    if abs(y2 - y1) >= abs(x2 - x1):
        # mostly vertical
        direction = 1 if y2 > y1 else -1
        draw.polygon(
            [(x2, y2), (x2 - 8, y2 - 14 * direction), (x2 + 8, y2 - 14 * direction)],
            fill=color,
        )
    else:
        direction = 1 if x2 > x1 else -1
        draw.polygon(
            [(x2, y2), (x2 - 14 * direction, y2 - 8), (x2 - 14 * direction, y2 + 8)],
            fill=color,
        )
    if label:
        mx, my = (x1 + x2) // 2, (y1 + y2) // 2
        draw.text((mx + 8, my - 18), label, fill=MUTED, font=font(14))


def title_block(draw, text: str, subtitle: str = ""):
    draw.text((48, 28), text, fill=INK, font=font(36, True))
    if subtitle:
        draw.text((48, 78), subtitle, fill=MUTED, font=font(18))


def footer(draw, h: int, note: str):
    draw.text((48, h - 40), note, fill=MUTED, font=font(14))


def save(img: Image.Image, name: str):
    path = OUT / name
    img.save(path, "PNG", optimize=True)
    print("wrote", path)


def diagram_project_architecture():
    img, d = new_canvas(2400, 1700)
    title_block(
        d,
        "BENQ — System Architecture",
        "Derived from config/, apps/, deploy/nginx.conf, docker-compose.yml, ASGI/WSGI (read-only analysis)",
    )

    # Client
    box(d, 80, 140, 420, 200, "Clients", [
        "Browser (SSR HTML + static JS/CSS)",
        "templates/*.html + static/js/*",
        "WebSocket client (chat.js)",
        "Mobile / desktop browsers",
    ], accent=CLIENT)

    # Edge
    box(d, 580, 140, 480, 200, "Edge / Reverse Proxy", [
        "nginx (deploy/nginx.conf)",
        "TLS termination (deployment)",
        "/static → staticfiles/",
        "/media → media/ (nosniff + CSP)",
        "/ws → Daphne upgrade",
        "/ → Daphne HTTP",
    ], accent=EDGE)

    # Django runtime
    box(d, 1140, 120, 560, 240, "ASGI Runtime", [
        "Daphne → config.asgi:application",
        "ProtocolTypeRouter:",
        "  http → Django ASGI",
        "  websocket → AllowedHostsOriginValidator",
        "               + AuthMiddlewareStack",
        "WSGI fallback: config.wsgi (prod default)",
    ], accent=DJANGO)

    # Middleware stack
    box(d, 80, 420, 700, 280, "HTTP Middleware Stack", [
        "SecurityMiddleware",
        "ContentSecurityPolicyMiddleware (CSP)",
        "SessionMiddleware",
        "LocaleMiddleware",
        "CommonMiddleware",
        "CsrfViewMiddleware",
        "AuthenticationMiddleware",
        "MessageMiddleware",
        "XFrameOptionsMiddleware",
        "(prod) WhiteNoise after SecurityMiddleware",
    ], accent=SEC)

    # Auth
    box(d, 820, 420, 520, 280, "AuthN / AuthZ", [
        "Custom User: accounts.User",
        "USERNAME_FIELD = phone",
        "Argon2id password hashing",
        "SessionAuthentication (DRF)",
        "Panel: staff + panel.* perms",
        "Admin: Django Admin lockdown",
        "OTP reset: cache HMAC codes",
        "WS: participant checks + rate limit",
    ], accent=SEC)

    # Apps
    box(d, 1380, 420, 920, 280, "Django Apps (INSTALLED_APPS)", [
        "accounts · shops · catalog · messaging",
        "orders · content · panel · core",
        "Views / forms / services / panel RBAC",
        "orders.services · orders.payments",
        "catalog.api (DRF ListingViewSet)",
        "panel.* capability permissions",
        "core SEO / sitemaps / CSP helpers",
    ], accent=DJANGO)

    # Data stores
    box(d, 80, 780, 520, 260, "Primary Database", [
        "Dev default: SQLite (db.sqlite3)",
        "Prod required: PostgreSQL",
        "DATABASE_URL (django-environ)",
        "ORM models in apps/*/models.py",
        "docker-compose: postgres:16",
    ], accent=STORE)

    box(d, 640, 780, 520, 260, "Cache / Channels", [
        "If REDIS_URL set:",
        "  RedisCache + RedisChannelLayer",
        "Else (local):",
        "  LocMemCache + InMemoryChannelLayer",
        "Used for: login/OTP throttles,",
        "  chat channel layer, short-lived OTP",
    ], accent=CACHE)

    box(d, 1200, 780, 480, 260, "File Storage", [
        "MEDIA_ROOT = media/",
        "listings/, brands/, banners/",
        "STATIC → static/ + collectstatic",
        "Prod: nginx serves static/media",
        "Prod WhiteNoise for static fallback",
    ], accent=STORE)

    box(d, 1720, 780, 560, 260, "External Services", [
        "ZarinPal / sandbox payments",
        "  (orders.payments adapters)",
        "SMS provider (HttpSmsBackend)",
        "  via SMS_* env — optional",
        "Optional Digikala CDN images",
        "  (seed listings; CSP_IMG_SRC_EXTRA)",
        "No Celery / no cron workers found",
    ], accent=EXT)

    # Background note
    box(d, 80, 1100, 700, 160, "Background / Async", [
        "No Celery / RQ / cron jobs in codebase",
        "Async path: Channels WebSocket consumer",
        "  messaging.ConversationConsumer",
        "Management commands: seed_* only",
    ], accent=PANEL)

    box(d, 820, 1100, 700, 160, "API Surface", [
        "SSR routes: /, /phones/, /shops/, …",
        "DRF: /api/listings/ (read-only public)",
        "Panel SSR: /panel/* (staff)",
        "Admin: /admin/",
        "WS: /ws/messages/<id>/",
    ], accent=CLIENT)

    box(d, 1560, 1100, 720, 160, "Security Boundaries", [
        "Browser ↛ secrets (env only)",
        "Card data never hits BENQ (gateway redirect)",
        "Panel capabilities ≠ is_staff alone",
        "CSP Report-Only by default",
    ], accent=SEC)

    # Flow arrows (simplified)
    arrow(d, 290, 340, 290, 420, CLIENT, "HTTPS")
    arrow(d, 820, 240, 1140, 220, EDGE)
    arrow(d, 1420, 360, 1420, 420, DJANGO)
    arrow(d, 430, 700, 340, 780, STORE, "ORM")
    arrow(d, 1080, 700, 900, 780, CACHE)
    arrow(d, 1700, 700, 1440, 780, STORE)
    arrow(d, 2000, 700, 2000, 780, EXT)

    footer(d, 1700, "Source of truth: repository code inspected 2026-12-07 · No invented services")
    save(img, "project-architecture.png")


def diagram_backend_modules():
    img, d = new_canvas(2200, 1500)
    title_block(
        d,
        "BENQ — Backend Modules & Dependencies",
        "Edges = import/FK/runtime coupling observed in apps/*",
    )

    modules = [
        (80, 160, "accounts", ["User model", "Auth views/forms", "OTP + SMS backends", "Throttling", "Validators"], SEC),
        (480, 160, "shops", ["Shop 1:1 User", "Public shop pages", "Status workflow"], DJANGO),
        (880, 160, "catalog", ["Brand, Listing", "Images, Favorites", "PriceHistory", "DRF API", "Slugs SEO"], DJANGO),
        (1280, 160, "messaging", ["Conversation/Message", "WS consumer", "routing.py"], CLIENT),
        (1680, 160, "orders", ["Cart, Coupon, Order", "Payment, Reviews", "services + payments"], STORE),
        (280, 520, "content", ["Banner", "SiteText"], DJANGO),
        (720, 520, "panel", ["Staff SSR panel", "RBAC capabilities", "AuditLog", "Reports"], PANEL),
        (1160, 520, "core", ["Home/SEO/CSP", "Sitemaps/robots", "Context processors"], EDGE),
        (1600, 520, "config", ["settings.{base,dev,prod}", "urls / asgi / wsgi"], EDGE),
    ]
    for x, y, name, lines, color in modules:
        box(d, x, y, 360, 240, f"apps.{name}" if name != "config" else "config", lines, accent=color)

    # dependency arrows (verified conceptual)
    deps = [
        ((480, 400), (300, 400), "FK owner"),
        ((880, 400), (660, 400), "FK shop"),
        ((880, 400), (260, 400), "FK seller"),
        ((1280, 400), (1060, 400), "FK listing"),
        ((1280, 400), (260, 400), "FK users"),
        ((1680, 400), (1060, 400), "FK listing"),
        ((1680, 400), (260, 400), "FK buyer/seller"),
        ((900, 520), (1060, 400), "moderates"),
        ((900, 520), (1860, 400), "orders/payments"),
        ((900, 520), (460, 400), "users/shops"),
        ((1340, 520), (1060, 400), "SEO pages"),
        ((1780, 520), (1340, 640), "loads apps"),
    ]
    for (x1, y1), (x2, y2), label in deps:
        arrow(d, x1, y1, x2, y2, LINE, label)

    box(d, 80, 860, 2040, 280, "Cross-cutting", [
        "Templates: templates/ (SSR) · Static: static/js|css · Media uploads: media/",
        "Auth: phone login/register · password change · SMS OTP reset · panel staff + panel.* permissions",
        "Integrations: ZarinPal/sandbox (orders.payments) · SMS Http/Null backends (accounts.sms) · optional Redis",
        "Not present: Celery, separate SPA frontend, GraphQL, microservice split",
    ], accent=MUTED, title_size=24)

    footer(d, 1500, "Module boundaries match Django app packages under apps/")
    save(img, "backend-modules.png")


def erd_entity(draw, x, y, w, h, name, table, fields, accent=DJANGO):
    rounded(draw, (x, y, x + w, y + h), fill=WHITE, outline=accent, width=2, radius=10)
    draw.rectangle((x, y, x + w, y + 44), fill=accent)
    draw.text((x + 10, y + 10), name, fill=WHITE, font=font(18, True))
    draw.text((x + 10, y + 50), f"table: {table}", fill=MUTED, font=font(13))
    ty = y + 72
    for field in fields:
        draw.text((x + 10, ty), field, fill=INK, font=font(13))
        ty += 18
        if ty > y + h - 16:
            break


def diagram_database_erd():
    # Large canvas; domain-grouped ERD
    img, d = new_canvas(3200, 2200)
    title_block(
        d,
        "BENQ — Database ERD (Application Models)",
        "Field lists are structural only · password hashes / secrets / PII values never shown",
    )

    # Accounts / auth domain
    d.text((80, 130), "Domain: Accounts & Auth", fill=SEC, font=font(22, True))
    erd_entity(
        d, 80, 170, 420, 280, "User", "accounts_user",
        [
            "PK id BigAuto",
            "phone Char unique  (USERNAME)",
            "password Char  (hashed)",
            "role Char",
            "city Char",
            "first_name / last_name / email",
            "is_staff / is_superuser / is_active",
            "last_login / date_joined",
            "M2M groups, user_permissions",
        ],
        SEC,
    )

    # Shops
    d.text((560, 130), "Domain: Shops", fill=DJANGO, font=font(22, True))
    erd_entity(
        d, 560, 170, 380, 240, "Shop", "shops_shop",
        [
            "PK id",
            "FK owner → User (OneToOne)",
            "name / slug unique",
            "city / phone / description",
            "status pending|approved|blocked",
            "created_at / updated_at",
        ],
    )

    # Catalog
    d.text((1000, 130), "Domain: Catalog", fill=DJANGO, font=font(22, True))
    erd_entity(
        d, 1000, 170, 380, 220, "Brand", "catalog_brand",
        [
            "PK id",
            "name unique / slug unique",
            "group / logo FileField",
            "is_active / sort_order",
        ],
    )
    erd_entity(
        d, 1420, 170, 460, 360, "Listing", "catalog_listing",
        [
            "PK id",
            "FK seller → User",
            "FK shop → Shop null",
            "FK brand → Brand PROTECT",
            "category phone|accessory idx",
            "model_name / model_name_en",
            "slug unique",
            "storage_gb / ram_gb / color*",
            "condition / battery / repair / registry",
            "price Decimal / city / description",
            "seller_kind / status / is_featured",
            "published_at / created_at / updated_at",
            "IDX (status,-published_at) (city) (price)",
        ],
    )
    erd_entity(
        d, 1920, 170, 360, 180, "ListingImage", "catalog_listingimage",
        [
            "PK id",
            "FK listing → Listing",
            "image ImageField",
            "sort_order / created_at",
        ],
    )
    erd_entity(
        d, 2320, 170, 380, 180, "Favorite", "catalog_favorite",
        [
            "PK id",
            "FK user → User",
            "FK listing → Listing",
            "UNIQUE (user, listing)",
            "created_at",
        ],
    )
    erd_entity(
        d, 2740, 170, 380, 180, "ListingPriceHistory", "catalog_listingpricehistory",
        [
            "PK id",
            "FK listing → Listing",
            "price Decimal",
            "recorded_at indexed",
            "IDX (listing, recorded_at)",
        ],
    )

    # Messaging
    d.text((80, 520), "Domain: Messaging", fill=CLIENT, font=font(22, True))
    erd_entity(
        d, 80, 560, 420, 220, "Conversation", "messaging_conversation",
        [
            "PK id",
            "FK listing → Listing",
            "FK buyer → User",
            "FK seller → User",
            "UNIQUE (listing, buyer)",
            "created_at / updated_at",
        ],
        CLIENT,
    )
    erd_entity(
        d, 560, 560, 400, 200, "Message", "messaging_message",
        [
            "PK id",
            "FK conversation",
            "FK sender → User",
            "body Text",
            "created_at / read_at",
            "IDX (conversation, read_at)",
        ],
        CLIENT,
    )

    # Orders / finance
    d.text((1040, 520), "Domain: Orders & Payments", fill=STORE, font=font(22, True))
    erd_entity(
        d, 1040, 560, 380, 180, "CartItem", "orders_cartitem",
        [
            "PK id",
            "FK user → User",
            "FK listing → Listing",
            "UNIQUE (user, listing)",
            "created_at",
        ],
        STORE,
    )
    erd_entity(
        d, 1460, 560, 420, 260, "Coupon", "orders_coupon",
        [
            "PK id",
            "code unique",
            "kind percent|fixed / value",
            "max_discount / min_order_total",
            "starts_at / ends_at",
            "usage_limit / per_user_limit",
            "FK created_by → User null",
            "is_active / timestamps",
        ],
        STORE,
    )
    erd_entity(
        d, 1920, 560, 480, 340, "Order", "orders_order",
        [
            "PK id",
            "number unique",
            "FK buyer → User PROTECT",
            "status / shipping_status",
            "total / discount_amount",
            "FK coupon null + coupon_code",
            "recipient_name / phone / city / address",
            "tracking_code / admin_note",
            "paid_at / shipped_at / delivered_at",
            "IDX (status, created_at) (status, paid_at)",
        ],
        STORE,
    )
    erd_entity(
        d, 2440, 560, 400, 240, "OrderItem", "orders_orderitem",
        [
            "PK id",
            "FK order → Order",
            "FK listing null SET_NULL",
            "FK seller → User null",
            "title / price snapshot",
        ],
        STORE,
    )
    erd_entity(
        d, 1040, 960, 420, 220, "Payment", "orders_payment",
        [
            "PK id",
            "FK order → Order",
            "gateway / authority unique",
            "ref_id / amount / status",
            "created_at / updated_at",
            "(no card data stored)",
        ],
        STORE,
    )
    erd_entity(
        d, 1500, 960, 420, 220, "ShippingEvent", "orders_shippingevent",
        [
            "PK id",
            "FK order → Order",
            "status / tracking_code / note",
            "FK created_by → User null",
            "created_at",
        ],
        STORE,
    )
    erd_entity(
        d, 1960, 960, 440, 240, "SellerReview", "orders_sellerreview",
        [
            "PK id",
            "FK order / seller / buyer",
            "rating 1..5 CHECK",
            "comment / is_visible",
            "UNIQUE (order, seller)",
            "moderated_at / created_at",
        ],
        STORE,
    )

    # Content + panel
    d.text((80, 860), "Domain: Content", fill=DJANGO, font=font(22, True))
    erd_entity(
        d, 80, 900, 400, 240, "Banner", "content_banner",
        [
            "PK id",
            "title / kicker / cta_text",
            "link_url / image",
            "placement / sort_order",
            "is_active / starts_at / ends_at",
            "timestamps",
        ],
    )
    erd_entity(
        d, 520, 900, 340, 160, "SiteText", "content_sitetext",
        [
            "PK id",
            "key Char unique",
            "value Text",
            "updated_at",
        ],
    )

    d.text((2480, 860), "Domain: Panel", fill=PANEL, font=font(22, True))
    erd_entity(
        d, 2480, 900, 440, 240, "AuditLog", "panel_auditlog",
        [
            "PK id",
            "FK actor → User null",
            "actor_label / action",
            "target_type / target_id",
            "summary / ip_address",
            "created_at",
            "IDX (action, -created_at)",
        ],
        PANEL,
    )
    erd_entity(
        d, 2480, 1180, 440, 160, "PanelCapability", "(unmanaged)",
        [
            "managed=False (no table rows)",
            "Permissions only:",
            "refund_orders, export_reports,",
            "reverify_payments, manage_users",
        ],
        PANEL,
    )

    # Relationship legend / key links
    d.text((80, 1280), "Key relationships (cardinality)", fill=INK, font=font(22, True))
    rels = [
        "User 1—1 Shop (owner)",
        "User 1—* Listing (seller) · Shop 1—* Listing · Brand 1—* Listing",
        "Listing 1—* ListingImage · Listing 1—* ListingPriceHistory · User *—* Listing via Favorite",
        "Listing 1—* Conversation · Conversation 1—* Message",
        "User 1—* CartItem · Listing 1—* CartItem",
        "User 1—* Order (buyer) · Order 1—* OrderItem · Order 1—* Payment · Order 1—* ShippingEvent",
        "Order/Seller/Buyer → SellerReview (unique per order+seller)",
        "Django auth tables also present: auth_group, auth_permission, django_session, django_admin_log (framework)",
    ]
    ty = 1320
    for line in rels:
        d.text((80, ty), "• " + line, fill=MUTED, font=font(16))
        ty += 28

    # Draw a few explicit FK arrows in catalog zone
    arrow(d, 560 + 190, 410, 1420 + 40, 350, LINE, "1:1 owner")
    arrow(d, 260, 450, 1420, 300, LINE, "seller")
    arrow(d, 1190, 390, 1420, 300, LINE, "brand")
    arrow(d, 1650, 530, 2100, 350, LINE, "1:* images")

    footer(d, 2200, "Verified against apps/*/models.py and migrations · Unmanaged PanelCapability has permissions only")
    save(img, "database-erd.png")


def diagram_authentication_flow():
    img, d = new_canvas(2400, 1800)
    title_block(
        d,
        "BENQ — Authentication & Authorization Flows",
        "From apps/accounts and apps/panel — no secrets shown",
    )

    # Registration
    box(d, 80, 140, 520, 260, "1. Registration", [
        "POST /accounts/register/",
        "RegisterForm + password validators",
        "IP register throttle",
        "User.objects.create_user → set_password",
        "Optional Shop(pending) if role=shop",
        "login(request, user) session",
    ], accent=CLIENT)

    box(d, 660, 140, 520, 260, "2. Login", [
        "POST /accounts/login/",
        "PhoneAuthenticationForm",
        "authenticate(phone, password)",
        "check_password + Argon2/legacy",
        "Hash upgrade on success if needed",
        "Login attempt throttle (cache)",
    ], accent=SEC)

    box(d, 1240, 140, 520, 260, "3. Session Auth", [
        "SessionMiddleware cookie",
        "AuthenticationMiddleware",
        "DRF SessionAuthentication",
        "WS AuthMiddlewareStack",
        "CSRF on state-changing POSTs",
    ], accent=SEC)

    box(d, 1820, 140, 500, 260, "4. Password Change", [
        "Login required",
        "/accounts/password/",
        "PasswordChangeForm",
        "set_password via form.save()",
        "update_session_auth_hash",
    ], accent=DJANGO)

    # OTP reset
    box(d, 80, 480, 700, 320, "5. SMS OTP Password Reset", [
        "POST /accounts/password-reset/",
        "Normalize phone · request throttle",
        "If user exists: generate OTP, HMAC store in cache",
        "SMS backend send (Null fails closed)",
        "Generic success (anti-enumeration)",
        "POST verify → session reset keys",
        "POST confirm → set_password + flush sessions",
        "No OTP bypass path",
    ], accent=EXT)

    box(d, 840, 480, 700, 320, "6. Authorization Layers", [
        "Public pages: anyone",
        "Buyer/seller: login_required + ownership",
        "Messaging: conversation participant",
        "Panel: is_staff (+ active)",
        "Sensitive panel actions:",
        "  panel.refund_orders",
        "  panel.export_reports",
        "  panel.reverify_payments",
        "  panel.manage_users",
        "Superuser bypasses capabilities",
    ], accent=PANEL)

    box(d, 1600, 480, 700, 320, "7. Admin & Panel", [
        "Django Admin /admin/ (staff)",
        "Staff panel /panel/* SSR",
        "Denied capability → HTTP 403",
        "AuditLog for sensitive actions",
        "Self-escalation blocked",
        "Non-superuser cannot edit staff",
    ], accent=PANEL)

    # Flow arrows
    arrow(d, 340, 400, 340, 480, CLIENT)
    arrow(d, 920, 400, 920, 480, SEC)
    arrow(d, 1500, 400, 1180, 480, SEC)
    arrow(d, 2070, 400, 1950, 480, DJANGO)

    box(d, 80, 880, 2220, 200, "Password storage (verified)", [
        "Field accounts_user.password stores Django encoded hashes only (never plaintext).",
        "Configured primary hasher: Argon2PasswordHasher (argon2id). Legacy PBKDF2 hashes may remain until successful login upgrade.",
        "OTP codes are not passwords: HMAC digests in cache with TTL/attempt limits; never logged.",
    ], accent=STORE)

    box(d, 80, 1140, 2220, 220, "Request path (auth-sensitive)", [
        "Browser → nginx → Daphne/Django → Middleware (CSP, Session, CSRF, Auth) → View/Form →",
        "UserManager.set_password / check_password / panel capability_required → Database / Cache → Response",
        "Payment auth is separate: gateway redirect; BENQ stores authority/ref_id only.",
    ], accent=EDGE)

    footer(d, 1800, "Flows verified against accounts/views.py, forms.py, otp.py, panel/permissions.py")
    save(img, "authentication-flow.png")


def diagram_data_flow():
    img, d = new_canvas(2400, 1700)
    title_block(
        d,
        "BENQ — Primary Data Flows",
        "Happy-path flows observed in views/services/payments/consumers",
    )

    flows = [
        (80, 140, "A. Browse & Search (SSR)", [
            "Browser GET /phones/ …",
            "catalog views + Listing.objects.public()",
            "PostgreSQL/SQLite read",
            "HTML + lazy images from /media or CDN",
            "Optional /api/listings/ JSON",
        ], CLIENT),
        (520, 140, "B. Listing Create", [
            "Seller POST multipart",
            "catalog forms + validators",
            "Listing + ListingImage rows",
            "Files → MEDIA_ROOT",
            "assign_listing_slug after PK",
            "Panel may publish/reject",
        ], DJANGO),
        (960, 140, "C. Cart → Checkout", [
            "CartItem rows per user",
            "orders.services.checkout",
            "Create Order + OrderItems",
            "Reserve listings pending pay",
            "Optional Coupon apply",
        ], STORE),
        (1400, 140, "D. Payment", [
            "orders.payments adapter",
            "Redirect to ZarinPal/sandbox",
            "Callback → verify authority",
            "Payment + Order status update",
            "No card data at BENQ",
        ], EXT),
        (1840, 140, "E. Shipping / Refund", [
            "Panel order_action",
            "ShippingEvent history",
            "refund_orders capability",
            "orders.services.refund_order",
            "AuditLog entry",
        ], PANEL),
    ]
    for x, y, title, lines, color in flows:
        box(d, x, y, 400, 280, title, lines, accent=color)

    # Second row
    box(d, 80, 500, 520, 280, "F. Messaging", [
        "HTTP create/open conversation",
        "WS /ws/messages/<id>/",
        "ConversationConsumer",
        "Auth + participant check",
        "Message persist + broadcast",
        "Channel layer (Redis/InMemory)",
    ], accent=CLIENT)

    box(d, 640, 500, 520, 280, "G. Favorites / Price History", [
        "Favorite unique(user,listing)",
        "ListingPriceHistory snapshots",
        "Chart.js reads SSR JSON/data",
        "Compare UI: localStorage JS",
    ], accent=DJANGO)

    box(d, 1200, 500, 520, 280, "H. Content & SEO", [
        "Banner.live() on home",
        "SiteText overrides",
        "core.seo + sitemaps",
        "robots / canonical / JSON-LD",
    ], accent=EDGE)

    box(d, 1760, 500, 520, 280, "I. Throttles / OTP Cache", [
        "Login/register counters",
        "OTP request/verify limits",
        "django cache backend",
        "LocMem or Redis",
    ], accent=CACHE)

    # Storage lane
    box(d, 80, 860, 2240, 200, "Persistent & transient stores", [
        "DB: users, shops, catalog, carts/orders/payments, chats, content, audit",
        "Media filesystem (or nginx alias): listing/brand/banner images",
        "Cache: throttles, OTP digests, channel layer presence",
        "External: payment gateway API · SMS HTTP API (if configured)",
    ], accent=STORE)

    # Vertical arrows suggesting progression
    for x in (280, 720, 1160, 1600, 2040):
        arrow(d, x, 420, x, 500, LINE)

    arrow(d, 1200, 780, 1200, 860, STORE, "persist")

    box(d, 80, 1120, 2240, 180, "Deployment data path (documented)", [
        "Client → nginx → Daphne (config.asgi) → Django apps → DB/Cache/Media",
        "docker-compose provides local postgres:16 + redis:7 (not the app container itself)",
        "Production settings require Postgres + ZarinPal; REDIS_URL optional but recommended for multi-process",
    ], accent=EDGE)

    footer(d, 1700, "No background worker queue detected; async limited to Channels WebSockets")
    save(img, "data-flow.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    diagram_project_architecture()
    diagram_backend_modules()
    diagram_database_erd()
    diagram_authentication_flow()
    diagram_data_flow()
    print("done")


if __name__ == "__main__":
    main()
