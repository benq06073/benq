# Lighthouse PWA audit (BENQ)

Date: 2026-12-08  
Target: `http://127.0.0.1:8767/` (local Django; localhost is a secure context)  
Tool: Lighthouse **11.7.1** (category `pwa`; Lighthouse 12+ removed the scored PWA category)

## Scores

| Category | Score |
| --- | --- |
| PWA | **100** |
| Best Practices | **100** |

HTML report: `home-pwa.report.html`  
JSON report: `home-pwa.report.json`

## Automated PWA checks

| Audit | Result |
| --- | --- |
| Installable manifest + service worker | PASS |
| Custom splash screen | PASS |
| Theme color | PASS |
| Maskable icon | PASS |
| Viewport | PASS |
| Content width | PASS |

## Manual PWA checks (Lighthouse)

These are unscored prompts, not failures:

- Cross-browser behavior
- Snappy page transitions on slow networks
- Deep-linkable URLs (SSR routes already provide this)

## Offline verification (browser + Cache Storage)

- Service worker active at `/sw.js`, scope `/`
- Precache includes `/offline/`, CSS/JS/fonts/icons
- Navigating to `/offline/` while offline serves the branded offline page
- HTML navigations are intentionally **network-only** (no caching of personalized pages); when the network fails, the SW falls back to `/offline/`

## Production note

Install prompts and full PWA eligibility on real devices require **HTTPS** (localhost is fine for local audits).
