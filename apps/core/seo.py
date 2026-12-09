"""Shared SEO helpers: absolute URLs, indexability, and JSON-LD payloads."""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlencode

from django.conf import settings
from django.urls import reverse


DEFAULT_META_DESCRIPTION = (
    "BENQ بازار خرید و فروش گوشی کارکرده و لوازم جانبی؛ آگهی شخصی و فروشگاه‌های تأییدشده."
)

# Query keys that may appear on an indexable catalog landing (category ± brand ± page).
INDEXABLE_LIST_KEYS = frozenset({"category", "brand", "page"})


def site_origin() -> str:
    return (getattr(settings, "SITE_URL", "") or "http://127.0.0.1:8000").rstrip("/")


def absolute_url(path: str) -> str:
    if not path:
        return site_origin() + "/"
    if path.startswith(("http://", "https://")):
        return path
    return f"{site_origin()}{path if path.startswith('/') else '/' + path}"


def absolute_request_path(request, path: str | None = None) -> str:
    target = path if path is not None else request.path
    return absolute_url(target)


def build_query_url(path: str, params: dict[str, Any]) -> str:
    cleaned = {key: value for key, value in params.items() if value not in (None, "", [])}
    query = urlencode(cleaned, doseq=True)
    return f"{path}?{query}" if query else path


def catalog_canonical_path(cleaned: dict[str, Any] | None, page_number: int = 1) -> str:
    """Canonical path for catalog list: only category/brand (+ page if > 1)."""
    path = reverse("catalog:list")
    params: dict[str, Any] = {}
    if cleaned:
        if cleaned.get("category"):
            params["category"] = cleaned["category"]
        if cleaned.get("brand"):
            params["brand"] = cleaned["brand"]
    if page_number > 1:
        params["page"] = page_number
    return build_query_url(path, params)


def catalog_should_noindex(cleaned: dict[str, Any] | None) -> bool:
    """
    Index only clean landings: bare list, category, or category+brand.
    Search and multi-facet combinations stay out of the index.
    """
    if not cleaned:
        return False
    if (cleaned.get("q") or "").strip():
        return True
    if (cleaned.get("model") or "").strip():
        return True
    noisy = (
        cleaned.get("group"),
        cleaned.get("storage_gb"),
        cleaned.get("ram_gb"),
        cleaned.get("condition"),
        cleaned.get("seller_kind"),
        cleaned.get("city"),
        cleaned.get("min_price"),
        cleaned.get("max_price"),
    )
    if any(value not in (None, "", []) for value in noisy):
        return True
    # Non-default sort on otherwise clean landings → avoid duplicate URLs.
    sort = cleaned.get("sort") or "newest"
    if sort != "newest":
        return True
    return False


def truncate_meta(text: str, limit: int = 160) -> str:
    value = " ".join((text or "").split())
    if len(value) <= limit:
        return value
    clipped = value[: limit - 1].rsplit(" ", 1)[0]
    return (clipped or value[: limit - 1]).rstrip("،,.; ") + "…"


# Prevent </script> break-out when embedding JSON inside HTML <script> tags.
_JSON_SCRIPT_ESCAPES = {
    ord(">"): "\\u003E",
    ord("<"): "\\u003C",
    ord("&"): "\\u0026",
}


def json_ld_dumps(data: Any) -> str:
    """Serialize JSON-LD for safe embedding inside HTML script tags."""
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).translate(_JSON_SCRIPT_ESCAPES)


def organization_schema() -> dict[str, Any]:
    from django.contrib.staticfiles.storage import staticfiles_storage

    return {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": "BENQ",
        "url": site_origin() + "/",
        "logo": absolute_url(staticfiles_storage.url("img/favicon.svg")),
        "description": DEFAULT_META_DESCRIPTION,
    }


def website_schema() -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "BENQ",
        "url": site_origin() + "/",
        "inLanguage": "fa-IR",
        "potentialAction": {
            "@type": "SearchAction",
            "target": {
                "@type": "EntryPoint",
                "urlTemplate": absolute_url(reverse("catalog:list")) + "?q={search_term_string}",
            },
            "query-input": "required name=search_term_string",
        },
    }


def breadcrumb_schema(items: list[tuple[str, str | None]]) -> dict[str, Any]:
    """items: list of (name, path_or_None). Last crumb may have path=None."""
    elements = []
    for position, (name, path) in enumerate(items, start=1):
        item: dict[str, Any] = {
            "@type": "ListItem",
            "position": position,
            "name": name,
        }
        if path:
            item["item"] = absolute_url(path)
        elements.append(item)
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": elements,
    }


def product_schema(listing, request=None) -> dict[str, Any]:
    from apps.catalog.models import Listing

    url = absolute_url(listing.get_absolute_url())
    image = None
    primary = listing.primary_image
    if primary and primary.image:
        image = absolute_url(primary.image.url)

    availability = "https://schema.org/InStock"
    if listing.status == Listing.Status.SOLD:
        availability = "https://schema.org/SoldOut"
    elif listing.status != Listing.Status.PUBLISHED:
        availability = "https://schema.org/OutOfStock"

    description = truncate_meta(
        (listing.description or "").strip()
        or f"{listing.brand.name} {listing.model_name} در {listing.city} — خرید از BENQ",
        300,
    )

    data: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": f"{listing.brand.name} {listing.model_name}",
        "description": description,
        "sku": listing.slug,
        "brand": {"@type": "Brand", "name": listing.brand.name},
        "url": url,
        "offers": {
            "@type": "Offer",
            "url": url,
            "priceCurrency": "IRR",
            "price": str(int(listing.price)),
            "availability": availability,
            "itemCondition": "https://schema.org/UsedCondition"
            if listing.category == Listing.Category.PHONE
            else "https://schema.org/NewCondition",
        },
    }
    if image:
        data["image"] = [image]
    if listing.color:
        data["color"] = listing.color
    if listing.model_name_en:
        data["alternateName"] = listing.model_name_en
    return data


def shop_schema(shop) -> dict[str, Any]:
    data: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Store",
        "name": shop.name,
        "url": absolute_url(shop.get_absolute_url()),
        "address": {
            "@type": "PostalAddress",
            "addressLocality": shop.city,
            "addressCountry": "IR",
        },
    }
    if shop.description:
        data["description"] = truncate_meta(shop.description, 300)
    if shop.phone:
        data["telephone"] = shop.phone
    return data
