from django.contrib.sitemaps import Sitemap
from django.db.models import Q
from django.urls import reverse

from apps.catalog.models import Listing
from apps.shops.models import Shop


class StaticViewSitemap(Sitemap):
    def items(self):
        return [
            ("core:home", 1.0, "daily"),
            ("catalog:list", 0.9, "hourly"),
            ("shops:list", 0.7, "daily"),
        ]

    def location(self, item):
        return reverse(item[0])

    def priority(self, item):
        return item[1]

    def changefreq(self, item):
        return item[2]


class CategoryLandingSitemap(Sitemap):
    changefreq = "hourly"
    priority = 0.85

    def items(self):
        return [
            {"category": Listing.Category.PHONE},
            {"category": Listing.Category.ACCESSORY},
        ]

    def location(self, item):
        return f"{reverse('catalog:list')}?category={item['category']}"


class ListingSitemap(Sitemap):
    changefreq = "daily"
    priority = 0.9

    def items(self):
        # Lean queryset (no prefetch); mirrors ListingQuerySet.public() filters.
        return (
            Listing.objects.filter(status=Listing.Status.PUBLISHED, seller__is_active=True)
            .filter(
                Q(seller_kind=Listing.SellerKind.PERSONAL)
                | Q(seller_kind=Listing.SellerKind.SHOP, shop__status=Shop.Status.APPROVED)
            )
            .order_by("-published_at", "-id")
        )

    def lastmod(self, obj):
        return obj.updated_at or obj.published_at

    def location(self, obj):
        return obj.get_absolute_url()


class ShopSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.6

    def items(self):
        return Shop.objects.filter(status=Shop.Status.APPROVED).order_by("name")

    def lastmod(self, obj):
        return obj.updated_at

    def location(self, obj):
        return obj.get_absolute_url()


SITEMAPS = {
    "static": StaticViewSitemap,
    "categories": CategoryLandingSitemap,
    "listings": ListingSitemap,
    "shops": ShopSitemap,
}
