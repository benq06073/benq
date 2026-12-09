from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.models import Listing
from apps.core.seo import absolute_url, breadcrumb_schema, shop_schema, truncate_meta
from apps.orders.reviews import recent_seller_reviews, seller_rating_summary
from apps.shops.forms import ShopForm
from apps.shops.models import Shop


def shop_list(request):
    shops = Shop.objects.filter(status=Shop.Status.APPROVED).order_by("name")
    return render(
        request,
        "shops/list.html",
        {
            "shops": shops,
            "seo_title": "فروشگاه‌های موبایل | BENQ",
            "seo_description": truncate_meta(
                "فهرست فروشگاه‌های تأییدشده موبایل در BENQ؛ خرید مطمئن از فروشندگان معتبر."
            ),
            "seo_canonical": absolute_url(reverse("shops:list")),
            "structured_data": [
                breadcrumb_schema(
                    [
                        ("خانه", reverse("core:home")),
                        ("فروشگاه‌ها", reverse("shops:list")),
                    ]
                )
            ],
        },
    )


def _can_manage(user, shop):
    return user.is_authenticated and (user.is_staff or user.pk == shop.owner_id)


def shop_detail(request, slug):
    shop = get_object_or_404(Shop, slug=slug)
    if shop.status != Shop.Status.APPROVED and not _can_manage(request.user, shop):
        raise Http404()
    listings = (
        Listing.objects.filter(shop=shop, seller__is_active=True)
        .select_related("brand", "seller", "shop")
        .prefetch_related("images")
    )
    if not _can_manage(request.user, shop):
        listings = listings.filter(status=Listing.Status.PUBLISHED)
    listings = listings.order_by("-published_at", "-created_at")
    recent_reviews = recent_seller_reviews(shop.owner)
    crumbs = [
        ("خانه", reverse("core:home")),
        ("فروشگاه‌ها", reverse("shops:list")),
        (shop.name, None),
    ]
    robots = "index, follow, max-image-preview:large"
    if shop.status != Shop.Status.APPROVED:
        robots = "noindex, nofollow"
    return render(
        request,
        "shops/detail.html",
        {
            "shop": shop,
            "listings": listings,
            "seller_rating": seller_rating_summary(shop.owner),
            "recent_reviews": recent_reviews,
            "seo_title": f"{shop.name} | BENQ",
            "seo_description": truncate_meta(
                (shop.description or "").strip()
                or f"فروشگاه {shop.name} در {shop.city} — خرید موبایل از BENQ."
            ),
            "seo_canonical": absolute_url(shop.get_absolute_url()),
            "seo_robots": robots,
            "seo_og_type": "profile",
            "structured_data": [shop_schema(shop), breadcrumb_schema(crumbs)],
            "breadcrumbs": crumbs,
        },
    )


@login_required
def shop_edit(request):
    user = request.user
    if user.role == User.Role.PERSONAL:
        messages.info(request, "حساب فروشنده شخصی جدا از حساب فروشگاه است.")
        return redirect("accounts:profile")
    shop = user.owned_shop()
    if shop and shop.status == Shop.Status.BLOCKED and not user.is_staff:
        messages.error(request, "این فروشگاه مسدود شده است.")
        return redirect("accounts:profile")
    form = ShopForm(request.POST or None, instance=shop)
    if request.method == "POST" and form.is_valid():
        shop = form.save(commit=False)
        shop.owner = user
        if not shop.phone:
            shop.phone = user.phone
        if shop.pk is None:
            shop.status = Shop.Status.PENDING
        shop.save()
        if user.role != User.Role.SHOP:
            user.role = User.Role.SHOP
            user.save(update_fields=["role"])
        messages.success(request, "اطلاعات فروشگاه ذخیره شد. انتشار صفحه پس از تأیید مدیریت انجام می‌شود.")
        return redirect("accounts:profile")
    return render(
        request,
        "shops/form.html",
        {
            "form": form,
            "shop": shop,
            "seo_title": "صفحه فروشگاه | BENQ",
            "seo_robots": "noindex, nofollow",
        },
    )
