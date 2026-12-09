import uuid

from django.utils.text import slugify


def listing_code(listing_id):
    """BENQ's own product code, derived from the listing id (e.g. ``bq-000015``)."""
    return f"bq-{listing_id:06d}"


def temporary_listing_slug():
    """Random placeholder used only until the listing has an id."""
    return f"tmp-{uuid.uuid4().hex}"


def build_listing_slug(brand_slug, model_name, listing_id):
    """Final slug: BENQ code first, then brand/model, e.g. ``bq-000015-samsung-galaxy-s25-fe``."""
    descriptive = slugify(f"{brand_slug}-{model_name}") or "phone"
    return f"{listing_code(listing_id)}-{descriptive[:120]}"


def listing_slug_source(listing):
    """Prefer English model name for stable Latin slugs; fall back to Persian model name."""
    return (getattr(listing, "model_name_en", "") or "").strip() or listing.model_name


def assign_listing_slug(listing):
    """
    Set the final BENQ product URL slug on a saved listing.

    Always call this after the first save (when ``listing.pk`` exists).
    Never invent Digikala/`dk-`/`acc-dk-` prefixes — product links belong to BENQ.
    """
    if not listing.pk:
        raise ValueError("assign_listing_slug requires a saved listing with a primary key")
    listing.slug = build_listing_slug(listing.brand.slug, listing_slug_source(listing), listing.pk)
    return listing.slug
