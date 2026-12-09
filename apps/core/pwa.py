"""Progressive Web App helpers: versioned precache, manifest, and SW body."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from django.conf import settings
from django.contrib.staticfiles.finders import find as find_static
from django.contrib.staticfiles.storage import staticfiles_storage
from django.urls import reverse


# Public shell assets that must survive offline and drive CACHE_VERSION.
PRECACHE_STATIC = (
    "css/benq.css",
    "js/main.js",
    "js/compare.js",
    "js/search-suggest.js",
    "js/pwa.js",
    "img/favicon.svg",
    "img/logo-mark.png",
    "img/logo-mark-on-dark.png",
    "img/logo-horizontal-on-dark.png",
    "img/pwa/icon-192.png",
    "img/pwa/icon-512.png",
    "img/pwa/icon-512-maskable.png",
    "img/pwa/apple-touch-icon.png",
    "fonts/Vazirmatn-FD-Regular.woff2",
    "fonts/Vazirmatn-FD-Medium.woff2",
    "fonts/Vazirmatn-FD-SemiBold.woff2",
    "fonts/Vazirmatn-FD-Bold.woff2",
)

# Paths the service worker must never intercept (auth, commerce, private APIs).
PRIVATE_PREFIXES = (
    "/accounts/",
    "/orders/",
    "/messages/",
    "/panel/",
    "/admin/",
    "/api/",
    "/ws/",
    "/phones/favorites/",
)

# Client-side: defer prompting for SW activation during checkout flows.
SENSITIVE_PATH_PREFIXES = (
    "/orders/cart",
    "/orders/checkout",
    "/orders/payment",
)


def static_asset_url(name: str) -> str:
    """Resolve a static path through the active storage (hashed in production)."""
    return staticfiles_storage.url(name)


def build_precache_urls() -> list[str]:
    urls: list[str] = [
        reverse("core:offline"),
        reverse("core:web_manifest"),
    ]
    for name in PRECACHE_STATIC:
        urls.append(static_asset_url(name))
    seen: set[str] = set()
    ordered: list[str] = []
    for url in urls:
        if url in seen:
            continue
        seen.add(url)
        ordered.append(url)
    return ordered


def _static_content_fingerprint() -> str:
    """Cheap fingerprint (mtime+size) so DEBUG unhashed URLs still bump CACHE_VERSION."""
    digest = hashlib.sha256()
    for name in PRECACHE_STATIC:
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        path = find_static(name)
        if not path:
            digest.update(b"missing")
            continue
        try:
            stat = Path(path).stat()
            digest.update(f"{stat.st_mtime_ns}:{stat.st_size}".encode("ascii"))
        except OSError:
            digest.update(b"unreadable")
        digest.update(b"\n")
    return digest.hexdigest()


def build_cache_version(precache_urls: list[str] | None = None) -> str:
    """Derive CACHE_VERSION from precache URLs and asset fingerprints."""
    urls = precache_urls if precache_urls is not None else build_precache_urls()
    payload = "\n".join(urls) + "\n#\n" + _static_content_fingerprint()
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
    return f"benq-pwa-{digest}"


def static_cache_mode() -> str:
    """Dev prefers fresh assets; production uses cache-first on hashed files."""
    return "network-first" if settings.DEBUG else "cache-first"


def build_web_manifest() -> dict[str, Any]:
    icon_192 = static_asset_url("img/pwa/icon-192.png")
    icon_512 = static_asset_url("img/pwa/icon-512.png")
    icon_maskable = static_asset_url("img/pwa/icon-512-maskable.png")
    return {
        "id": "/",
        "name": "BENQ | خرید و فروش موبایل کارکرده",
        "short_name": "BENQ",
        "description": (
            "BENQ بازار خرید و فروش گوشی کارکرده و لوازم جانبی؛ "
            "آگهی شخصی و فروشگاه‌های تأییدشده."
        ),
        "lang": "fa",
        "dir": "rtl",
        "start_url": "/?source=pwa",
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait-primary",
        "background_color": "#f3efe7",
        "theme_color": "#0F2C3C",
        "categories": ["shopping", "lifestyle"],
        "icons": [
            {
                "src": icon_192,
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": icon_512,
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": icon_maskable,
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
        "shortcuts": [
            {
                "name": "آگهی‌ها",
                "short_name": "آگهی‌ها",
                "url": "/phones/?source=pwa",
                "icons": [{"src": icon_192, "sizes": "192x192"}],
            },
            {
                "name": "فروشگاه‌ها",
                "short_name": "فروشگاه‌ها",
                "url": "/shops/?source=pwa",
                "icons": [{"src": icon_192, "sizes": "192x192"}],
            },
        ],
    }


def render_service_worker() -> str:
    """Render the service worker JavaScript with live CACHE_VERSION + PRECACHE."""
    precache = build_precache_urls()
    version = build_cache_version(precache)
    mode = static_cache_mode()
    return _SW_TEMPLATE.format(
        cache_version=json.dumps(version),
        precache=json.dumps(precache, ensure_ascii=False),
        private_prefixes=json.dumps(list(PRIVATE_PREFIXES), ensure_ascii=False),
        static_cache_mode=json.dumps(mode),
    )


_SW_TEMPLATE = """/* BENQ service worker — generated; never cache private/API/payment data. */
/* eslint-disable no-restricted-globals */
const CACHE_VERSION = {cache_version};
const PRECACHE = {precache};
const PRIVATE_PREFIXES = {private_prefixes};
const STATIC_CACHE_MODE = {static_cache_mode};

function isPrivatePath(pathname) {{
  return PRIVATE_PREFIXES.some(
    (prefix) => pathname === prefix.slice(0, -1) || pathname.startsWith(prefix)
  );
}}

function isStaticAsset(url) {{
  return url.origin === self.location.origin && url.pathname.startsWith("/static/");
}}

function isNavigationRequest(request) {{
  return (
    request.mode === "navigate" ||
    (request.method === "GET" &&
      (request.headers.get("accept") || "").includes("text/html"))
  );
}}

self.addEventListener("install", (event) => {{
  event.waitUntil(
    (async () => {{
      const cache = await caches.open(CACHE_VERSION);
      await Promise.all(
        PRECACHE.map(async (url) => {{
          try {{
            const response = await fetch(url, {{
              cache: "reload",
              credentials: "same-origin",
            }});
            if (response.ok) await cache.put(url, response);
          }} catch (_err) {{
            /* Precache best-effort; offline page is the hard requirement. */
          }}
        }})
      );
      /* First install only: activate immediately. Updates wait for user consent. */
      if (!self.registration.active) {{
        await self.skipWaiting();
      }}
    }})()
  );
}});

self.addEventListener("activate", (event) => {{
  event.waitUntil(
    (async () => {{
      const keys = await caches.keys();
      await Promise.all(
        keys
          .filter((key) => key !== CACHE_VERSION)
          .map((key) => caches.delete(key))
      );
      await self.clients.claim();
    }})()
  );
}});

self.addEventListener("message", (event) => {{
  if (event.data && event.data.type === "SKIP_WAITING") {{
    self.skipWaiting();
  }}
}});

self.addEventListener("fetch", (event) => {{
  const request = event.request;
  if (request.method !== "GET") return;

  let url;
  try {{
    url = new URL(request.url);
  }} catch (_err) {{
    return;
  }}

  if (url.origin !== self.location.origin) return;
  if (isPrivatePath(url.pathname)) return;
  if (url.pathname.startsWith("/media/")) return;

  if (url.pathname === "/offline/" || url.pathname === "/offline") {{
    event.respondWith(cacheFirst(request));
    return;
  }}

  if (isNavigationRequest(request)) {{
    event.respondWith(networkFirstNavigation(request));
    return;
  }}

  if (isStaticAsset(url)) {{
    if (STATIC_CACHE_MODE === "network-first") {{
      event.respondWith(networkFirstStatic(request));
    }} else {{
      event.respondWith(cacheFirst(request));
    }}
  }}
}});

async function networkFirstNavigation(request) {{
  // Never cache HTML navigations: pages are personalized (auth, cart, messages).
  try {{
    return await fetch(request);
  }} catch (_err) {{
    const cache = await caches.open(CACHE_VERSION);
    const offline = await cache.match("/offline/");
    if (offline) return offline;
    return new Response("آفلاین هستید. اتصال اینترنت را بررسی کنید.", {{
      status: 503,
      headers: {{ "Content-Type": "text/plain; charset=utf-8" }},
    }});
  }}
}}

async function networkFirstStatic(request) {{
  const cache = await caches.open(CACHE_VERSION);
  try {{
    /* bypass HTTP cache so soft refresh is not stuck on stale CSS/JS */
    const response = await fetch(request, {{ cache: "reload", credentials: "same-origin" }});
    if (response && response.ok && response.type === "basic") {{
      cache.put(request, response.clone()).catch(() => {{}});
    }}
    return response;
  }} catch (_err) {{
    const cached = await cache.match(request);
    return cached || Response.error();
  }}
}}

async function cacheFirst(request) {{
  const cache = await caches.open(CACHE_VERSION);
  const cached = await cache.match(request);
  if (cached) return cached;
  try {{
    const response = await fetch(request, {{ cache: "reload", credentials: "same-origin" }});
    if (response && response.ok && response.type === "basic") {{
      cache.put(request, response.clone()).catch(() => {{}});
    }}
    return response;
  }} catch (_err) {{
    return cached || Response.error();
  }}
}}
"""
