# BENQ SEO Guidelines

SEO is a permanent engineering standard for BENQ (Django + server-rendered templates). Every new page, route, component, and URL change must follow this document and `.cursor/rules/seo.mdc`.

## Stack realities

- Rendering: Django SSR templates (crawlable HTML by default). Prefer server-rendered content for indexable pages; do not move critical copy behind client-only JS.
- Public surface: `/`, `/phones/`, `/phones/<slug>/`, `/shops/`, `/shops/<slug>/`.
- Private/utility: accounts, orders, messages, panel, compare, favorites, create/edit — must stay out of the index.
- Absolute URLs use `SITE_URL` via `apps.core.seo`.

## Indexable vs noindex

| Surface | Index | Notes |
|---------|-------|--------|
| Home, clean catalog landings, listing detail (published), approved shops | Yes | Unique title + description + canonical |
| Search (`?q=`), multi-facet filters, non-default sort | No | `noindex, follow` + canonical to clean landing |
| Compare, auth, cart/checkout, favorites, seller dashboards, messaging, panel, admin, API | No | `noindex` (+ `nofollow` when private) |
| Unpublished listing preview / unapproved shop (owner view) | No | `noindex, nofollow` |

Clean catalog landings (indexable):

- `/phones/`
- `/phones/?category=phone|accessory`
- `/phones/?category=…&brand=<slug>`
- Pagination of the above (`&page=N`) with self-canonical

## Metadata standards

Context keys (preferred) from views:

- `seo_title`, `seo_description`, `seo_canonical`, `seo_robots`
- `seo_image`, `seo_og_type`, `seo_twitter_card`
- `structured_data` (list of Schema.org dicts)

Template blocks in `templates/base.html` as overrides: `title`, `meta_description`, `robots`, `canonical`, `og_*`, `twitter_*`, `extra_head`.

Rules:

1. Every indexable page needs a unique title (~50–60 chars useful) and unique meta description (~120–160 chars).
2. Canonical must be absolute and point at the preferred URL (no session/tracking params).
3. Open Graph + Twitter tags must match visible intent; product pages should use the primary image when present.
4. Never fabricate ratings, reviews, stock, or prices in meta or schema.

## URL standards

- Listing slugs: `assign_listing_slug` → `bq-{id:06d}-{brand}-{model}` (see listing-slugs rule).
- Prefer stable path URLs; query landings for category/brand are allowed and canonicalized.
- Do not invent Digikala-style prefixes in public URLs.
- URL changes require 301 redirects from old public URLs.

## Semantic HTML

- One clear `h1` per page.
- Logical `h2`/`h3` hierarchy; do not skip levels for styling.
- Use `main`, `nav`, `section`, `article`, `header`, `footer` appropriately.
- Breadcrumb UI + `BreadcrumbList` JSON-LD on important public pages.

## Images

- Meaningful `alt` describing the product/brand/banner purpose (not keyword stuffing).
- Decorative images: empty `alt=""` + `aria-hidden` when appropriate.
- Lazy-load below-the-fold images (`loading="lazy"`); primary/LCP image: `fetchpriority="high"`, no lazy.
- Prefer compressed uploads; add WebP/AVIF pipelines when media processing is introduced.

## Structured data

Helpers live in `apps/core/seo.py`; render with `{% json_ld item %}` (`apps.core.templatetags.seo`). The tag escapes `</script>` break-outs and applies the CSP nonce.

| Page | Schema |
|------|--------|
| Home | `Organization`, `WebSite` (+ `SearchAction`) |
| Listing detail | `Product` + `Offer`, `BreadcrumbList` |
| Catalog landings | `BreadcrumbList` |
| Shop detail | `Store`, `BreadcrumbList` |

Validate after changes (Google Rich Results Test / Schema Markup Validator). No fake AggregateRating.

## Discovery

- `GET /robots.txt` — allows public site; disallows admin/panel/api/private areas; points to sitemap.
- `GET /sitemap.xml` — static landings, category landings, published listings, approved shops (`apps.core.sitemaps`).
- New public model/page types must be added to the sitemap registry.

## Performance (Core Web Vitals)

Targets: LCP ≤ 2.5s, INP ≤ 200ms, CLS ≤ 0.1.

- Keep CSS/JS lean; defer non-critical scripts (already on base scripts).
- Avoid layout shift: reserve image space where possible; don’t inject late fonts without fallbacks.
- Do not add heavy third-party tags without review.
- Critical content must be in initial HTML.

## Internal linking

- Home → category/brand/product/shop entry points.
- Breadcrumbs on detail/list/shop.
- Descriptive anchor text (avoid “اینجا کلیک کنید”).
- Related/contextual links when adding new hubs.

## Checklist — new public page

1. Unique `seo_title` + `seo_description` + absolute `seo_canonical`
2. Correct `seo_robots` (index vs noindex)
3. Single `h1`, semantic landmarks
4. OG/Twitter image when a representative asset exists
5. JSON-LD if a clear Schema type applies
6. Sitemap entry (if durable public URL)
7. Internal links from relevant hubs
8. Image alts + lazy/LCP policy
9. No duplicate content vs an existing URL (or set canonical)
10. Mobile-usable and keyboard-accessible

## Checklist — before merging any change

- [ ] Indexability unchanged or intentionally updated
- [ ] No accidental `noindex` on money pages / product URLs
- [ ] No new duplicate title/description patterns
- [ ] URL changes include redirects
- [ ] Sitemap/robots updated if routes changed
- [ ] No critical content moved to client-only rendering
- [ ] Performance impact considered

## Environment

- Set production `SITE_URL=https://your-domain` so canonicals, OG URLs, sitemap, and robots are absolute and correct.
- Confirm تومان vs ریال mapping for `Offer.priceCurrency` with business before ads/Merchant Center use.
