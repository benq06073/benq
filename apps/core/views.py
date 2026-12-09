from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET

from apps.catalog.models import Brand, Listing
from apps.content.models import Banner
from apps.core.pwa import build_cache_version, build_web_manifest, render_service_worker
from apps.core.seo import (
    DEFAULT_META_DESCRIPTION,
    absolute_url,
    organization_schema,
    website_schema,
)
from apps.shops.models import Shop


def home(request):
    public = Listing.objects.public()
    phones = public.filter(category=Listing.Category.PHONE)
    accessories = public.filter(category=Listing.Category.ACCESSORY)
    featured = list(phones.filter(is_featured=True).order_by("-published_at")[:3])
    featured_ids = [listing.id for listing in featured]
    brand_counts = dict(phones.values("brand_id").annotate(c=Count("id")).values_list("brand_id", "c"))
    brands = list(Brand.objects.filter(is_active=True).order_by("sort_order", "name"))
    for brand in brands:
        brand.listing_count = brand_counts.get(brand.id, 0)
    return render(
        request,
        "core/home.html",
        {
            "brands": brands,
            "home_banners": list(Banner.objects.live(Banner.Placement.HOME)[:4]),
            "featured": featured,
            "new_listings": phones.exclude(id__in=featured_ids).order_by("-published_at", "-id")[:8],
            "shops": Shop.objects.filter(status=Shop.Status.APPROVED).order_by("name")[:4],
            "listing_count": public.count(),
            "phone_count": phones.count(),
            "accessory_count": accessories.count(),
            "shop_count": Shop.objects.filter(status=Shop.Status.APPROVED).count(),
            "city_count": public.values("city").distinct().count(),
            "seo_title": "BENQ | خرید و فروش موبایل کارکرده",
            "seo_description": DEFAULT_META_DESCRIPTION,
            "seo_canonical": absolute_url("/"),
            "structured_data": [organization_schema(), website_schema()],
        },
    )


def robots_txt(request):
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /panel/",
        "Disallow: /api/",
        "Disallow: /accounts/",
        "Disallow: /messages/",
        "Disallow: /orders/",
        "Disallow: /phones/compare/",
        "Disallow: /phones/favorites/",
        "Disallow: /phones/mine/",
        "Disallow: /phones/new/",
        "Disallow: /*/edit/",
        "Disallow: /*/delete/",
        "Disallow: /*/favorite/",
        "Disallow: /*/price-history/",
        "Disallow: /*/sold/",
        "Disallow: /shops/edit/",
        "Disallow: /offline/",
        "Disallow: /sw.js",
        f"Sitemap: {absolute_url('/sitemap.xml')}",
        "",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


@require_GET
@cache_control(max_age=0, no_cache=True, no_store=True, must_revalidate=True)
def service_worker(request):
    """Serve a dynamically versioned service worker with root scope '/'."""
    body = render_service_worker()
    response = HttpResponse(body, content_type="application/javascript; charset=utf-8")
    response["Service-Worker-Allowed"] = "/"
    response["X-BENQ-Cache-Version"] = build_cache_version()
    return response


@require_GET
@cache_control(max_age=300, must_revalidate=True)
def web_manifest(request):
    """Web app manifest with storage-resolved (hashed in production) icon URLs."""
    return JsonResponse(
        build_web_manifest(),
        json_dumps_params={"ensure_ascii": False, "separators": (",", ":")},
        content_type="application/manifest+json",
    )


@require_GET
def offline(request):
    return render(
        request,
        "core/offline.html",
        {
            "seo_title": "آفلاین | BENQ",
            "seo_robots": "noindex, nofollow",
        },
    )


def page_not_found(request, exception):
    return render(
        request,
        "404.html",
        {
            "seo_title": "صفحه پیدا نشد | BENQ",
            "seo_robots": "noindex, follow",
        },
        status=404,
    )
