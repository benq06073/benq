# BENQ PWA — Final Audit Report

Date: 2026-12-08  
Scope: read-only verification after PWA implementation (no feature changes).  
Environment: local Django `http://127.0.0.1:8770/` + Chromium automation + Django test client.

## 1) Successful tests

### Installability / metadata
- Manifest served (`/static/manifest.webmanifest`): `display=standalone`, RTL, icons 192/512/maskable, `start_url` set.
- Service worker served from `/sw.js` with `Service-Worker-Allowed: /`; active and controlling pages.
- Lighthouse PWA category previously scored **100** (`docs/security/lighthouse/`).
- iOS meta present: `apple-mobile-web-app-capable`, `title`, `status-bar-style`, `apple-touch-icon`.
- Install UI markup present: iOS step guide, Android native-install button hook, desktop instructions, footer/banner triggers.

### Service Worker / Cache / Offline
- Cache name `benq-pwa-v2` contains only public shell assets + `/offline/` (+ other `/static/*` after browsing).
- After authenticated browsing of `/accounts/profile/`, `/orders/cart/`, `/phones/mine/`: **no private paths** appeared in Cache Storage.
- SW code excludes `/accounts/`, `/orders/`, `/messages/`, `/panel/`, `/admin/`, `/api/`, `/ws/`, `/media/` and does not cache HTML navigations.
- Activate handler deletes caches whose name ≠ current `CACHE_VERSION`.
- Offline navigation to `/offline/` while network offline shows branded offline page.

### App functionality (with SW controlling the page)
- Home, catalog list, shop list, product detail load correctly.
- Search (`/phones/?q=samsung`) returns 200.
- Browser login (`09121000001`) succeeds under SW control; session welcome/account menu visible.
- Django client: cart page, add-to-cart (302), profile, mine listings, logout clears protected access.
- Admin login + panel routes (`/panel/`, products, orders, users, shops) return 200.
- Standalone detection helpers work (media query API + hide install UI when forced standalone class).

### Auth / Session vs PWA
- POST/login not intercepted by SW (GET-only handler).
- Private GETs bypass `respondWith` (network passthrough), so Django session cookies behave normally.
- No evidence of cached authenticated HTML/API responses in Cache Storage during this audit.

## 2) Identified problems

**No blocking bugs found that require code changes.**

### Observations / residual risks (not failures)
1. **Static asset freshness depends on `CACHE_VERSION`**  
   If CSS/JS content changes but the URL path stays the same and `CACHE_VERSION` is not bumped, `cache-first` may serve stale files until the version string changes. Current cleanup only removes *old cache names*.  
   - Severity: low / operational  
   - Suggested fix (needs approval): bump `CACHE_VERSION` on each static release, or use hashed filenames / short network-first for `benq.css`/`pwa.js`.

2. **Personalized non-prefixed HTML is network-only (by design)**  
   Pages like `/phones/mine/` are not in the private prefix list, but HTML is still not written to Cache Storage (navigation strategy never caches HTML). Offline fallback is `/offline/`, not a stale “mine” page. Acceptable; optional hardening would add explicit prefixes.

3. **Native install prompt timing**  
   On desktop Chrome, `beforeinstallprompt` may not fire until engagement heuristics are met; custom UI still provides instructions. Not a defect.

## 3) Tests that need a real device / real HTTPS host

| # | Item | Why local tools are insufficient |
| --- | --- | --- |
| 1 | Chrome Android native “Install app” + homescreen icon | Needs real Android Chrome + (usually) HTTPS public origin |
| 2 | Safari iPhone/iPad “Add to Home Screen” end-to-end | Needs real iOS Safari; no `beforeinstallprompt` |
| 3 | True standalone window (no browser chrome) after install | Requires installed PWA launch |
| 4 | iOS status bar / safe-area on notch devices | Hardware/Safari-specific |
| 5 | Full checkout → payment gateway → callback | External gateway + real payment flow |
| 6 | Push notifications (if ever added) | Not implemented; N/A |
| 7 | Multi-version update UX on installed devices | Needs installed app + redeployed SW version |

## Verdict

PWA implementation is **installable and safe with respect to private data caching** in the tested local environment. Core storefront, auth, cart, and panel flows work with an active service worker. Remaining confirmation is **device/HTTPS install smoke-testing** plus operational discipline around `CACHE_VERSION` bumps on static releases.

No code changes were made in this audit.
