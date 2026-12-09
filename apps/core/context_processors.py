def site(request):
    from django.conf import settings

    from apps.catalog.models import Brand, Listing
    from apps.core.pwa import build_cache_version
    from apps.core.seo import DEFAULT_META_DESCRIPTION, absolute_url, site_origin

    nav_brands = list(Brand.objects.filter(is_active=True).order_by("sort_order", "name"))
    popular_searches = list(
        Brand.objects.filter(
            is_active=True,
            listings__status=Listing.Status.PUBLISHED,
            listings__seller__is_active=True,
        )
        .distinct()
        .order_by("sort_order", "name")
        .values_list("name", flat=True)[:8]
    )
    # Bust browser/SW soft-refresh cache when CSS/JS/logo bytes change (esp. DEBUG).
    static_rev = build_cache_version().removeprefix("benq-pwa-")
    return {
        "SITE_NAME": "BENQ",
        "SITE_URL": site_origin(),
        "DEFAULT_META_DESCRIPTION": DEFAULT_META_DESCRIPTION,
        "canonical_url": absolute_url(request.path),
        "nav_brands": nav_brands,
        "popular_searches": popular_searches,
        "csp_nonce": getattr(request, "csp_nonce", ""),
        "PWA_ENABLED": getattr(settings, "PWA_ENABLED", True),
        "STATIC_REV": static_rev,
    }
