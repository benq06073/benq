from datetime import timedelta
from decimal import Decimal

import jdatetime
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.models import User
from apps.catalog.constants import BRAND_GROUPS, PRODUCT_CATEGORIES
from apps.catalog.forms import ListingFilterForm, ListingForm
from apps.catalog.images import attach_images, validate_uploaded_images
from apps.catalog.models import Brand, Favorite, Listing, ListingPriceHistory
from apps.catalog.slugs import assign_listing_slug, temporary_listing_slug
from apps.core.seo import (
    absolute_url,
    breadcrumb_schema,
    catalog_canonical_path,
    catalog_should_noindex,
    product_schema,
    truncate_meta,
)
from apps.core.templatetags.benq import DIGITS, fa_digits, fa_price
from apps.orders.reviews import recent_seller_reviews, seller_rating_summary
from apps.shops.models import Shop

PRICE_HISTORY_RANGES = {
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
    "3m": timedelta(days=90),
    "6m": timedelta(days=180),
    "1y": timedelta(days=365),
    "all": None,
}

COMPARE_MIN = 2
COMPARE_MAX = 4


def _parse_compare_slugs(raw):
    """Preserve order, drop empties/duplicates, and hard-cap at COMPARE_MAX."""
    slugs = []
    seen = set()
    for part in (raw or "").split(","):
        slug = part.strip()
        if not slug or slug in seen:
            continue
        seen.add(slug)
        slugs.append(slug)
        if len(slugs) >= COMPARE_MAX:
            break
    return slugs


def _compare_cell(text, raw=None):
    return {"text": text, "raw": text if raw is None else raw}


def _build_compare_rows(listings):
    """Side-by-side rows from real Listing fields only (no fabricated OEM specs)."""
    if not listings:
        return []

    def price_cell(listing):
        return _compare_cell(f"{fa_price(listing.price)} تومان", int(listing.price))

    def battery_cell(listing):
        if listing.battery_health is None:
            return _compare_cell("ثبت نشده", "")
        return _compare_cell(f"{fa_digits(listing.battery_health)}٪", listing.battery_health)

    def accessories_cell(listing):
        text = (listing.accessories or "").strip() or "—"
        return _compare_cell(text)

    def stock_cell(listing):
        if listing.status == Listing.Status.PUBLISHED:
            return _compare_cell("موجود", "published")
        return _compare_cell(listing.get_status_display(), listing.status)

    specs = [
        ("price", "قیمت", price_cell),
        ("brand", "برند", lambda listing: _compare_cell(listing.brand.name)),
        ("model", "مدل", lambda listing: _compare_cell(listing.model_name)),
        (
            "storage",
            "حافظه داخلی",
            lambda listing: _compare_cell(f"{fa_digits(listing.storage_gb)} گیگابایت", listing.storage_gb),
        ),
        (
            "ram",
            "رم",
            lambda listing: _compare_cell(f"{fa_digits(listing.ram_gb)} گیگابایت", listing.ram_gb),
        ),
        ("color", "رنگ", lambda listing: _compare_cell(listing.color)),
        ("city", "شهر", lambda listing: _compare_cell(listing.city)),
        (
            "condition",
            "وضعیت ظاهری",
            lambda listing: _compare_cell(listing.get_condition_display(), listing.condition),
        ),
        ("battery_health", "سلامت باتری", battery_cell),
        (
            "repair",
            "وضعیت تعمیر",
            lambda listing: _compare_cell(listing.get_repair_status_display(), listing.repair_status),
        ),
        (
            "registry",
            "رجیستری",
            lambda listing: _compare_cell(listing.get_registry_status_display(), listing.registry_status),
        ),
        ("accessories", "لوازم همراه", accessories_cell),
        (
            "seller_kind",
            "نوع فروشنده",
            lambda listing: _compare_cell(listing.get_seller_kind_display(), listing.seller_kind),
        ),
        ("stock", "وضعیت موجودی", stock_cell),
    ]

    rows = []
    for key, label, getter in specs:
        values = [getter(listing) for listing in listings]
        is_different = len({str(value["raw"]) for value in values}) > 1
        rows.append({"key": key, "label": label, "values": values, "is_different": is_different})
    return rows


def compare_view(request):
    """Public side-by-side comparison for 2–4 published listings, ordered by query slugs."""
    requested = _parse_compare_slugs(request.GET.get("slugs", ""))
    found = {
        listing.slug: listing
        for listing in Listing.objects.public().filter(
            slug__in=requested,
            category=Listing.Category.PHONE,
        )
    }
    listings = [found[slug] for slug in requested if slug in found]
    missing = [slug for slug in requested if slug not in found]
    return render(
        request,
        "catalog/compare.html",
        {
            "listings": listings,
            "rows": _build_compare_rows(listings),
            "compare_min": COMPARE_MIN,
            "compare_max": COMPARE_MAX,
            "can_compare": len(listings) >= COMPARE_MIN,
            "slots_left": max(0, COMPARE_MAX - len(listings)),
            "missing_slugs": missing,
            "seo_title": "مقایسه گوشی‌ها | BENQ",
            "seo_description": "مقایسه مشخصات و قیمت گوشی‌های انتخاب‌شده در BENQ.",
            "seo_robots": "noindex, nofollow",
            "seo_canonical": absolute_url(reverse("catalog:compare")),
        },
    )


def _apply_filters(queryset, cleaned):
    query = cleaned.get("q", "").strip()
    if query:
        queryset = queryset.filter(
            Q(model_name__icontains=query)
            | Q(model_name_en__icontains=query)
            | Q(brand__name__icontains=query)
            | Q(description__icontains=query)
            | Q(city__icontains=query)
        )
    model_query = cleaned.get("model", "").strip()
    if model_query:
        queryset = queryset.filter(Q(model_name__icontains=model_query) | Q(model_name_en__icontains=model_query))
    if cleaned.get("category"):
        queryset = queryset.filter(category=cleaned["category"])
    if cleaned.get("group"):
        queryset = queryset.filter(brand__group=cleaned["group"])
    if cleaned.get("brand"):
        queryset = queryset.filter(brand__slug=cleaned["brand"])
    if cleaned.get("storage_gb") is not None:
        queryset = queryset.filter(storage_gb=cleaned["storage_gb"])
    if cleaned.get("ram_gb") is not None:
        queryset = queryset.filter(ram_gb=cleaned["ram_gb"])
    if cleaned.get("condition"):
        queryset = queryset.filter(condition=cleaned["condition"])
    if cleaned.get("seller_kind"):
        queryset = queryset.filter(seller_kind=cleaned["seller_kind"])
    if cleaned.get("city"):
        queryset = queryset.filter(city=cleaned["city"])
    if cleaned.get("min_price") is not None:
        queryset = queryset.filter(price__gte=cleaned["min_price"])
    if cleaned.get("max_price") is not None:
        queryset = queryset.filter(price__lte=cleaned["max_price"])
    sort = cleaned.get("sort") or "newest"
    if sort == "price_asc":
        return queryset.order_by("price", "-published_at")
    if sort == "price_desc":
        return queryset.order_by("-price", "-published_at")
    return queryset.order_by("-published_at", "-id")


def listing_list(request):
    data = request.GET.copy()
    if not data.get("sort"):
        data["sort"] = "newest"
    form = ListingFilterForm(data)
    queryset = Listing.objects.public()
    heading = "آگهی‌ها"
    cleaned = {}
    brand_obj = None
    if form.is_valid():
        cleaned = form.cleaned_data
        queryset = _apply_filters(queryset, cleaned)
        if cleaned.get("q"):
            heading = f"نتیجه جست‌وجو برای «{cleaned['q'].strip()}»"
        else:
            parts = []
            if cleaned.get("category"):
                parts.append(dict(PRODUCT_CATEGORIES).get(cleaned["category"], ""))
            if cleaned.get("brand"):
                brand_obj = Brand.objects.filter(slug=cleaned["brand"], is_active=True).first()
                if brand_obj:
                    parts.append(brand_obj.name)
            if cleaned.get("group") and not parts:
                parts.append(dict(BRAND_GROUPS).get(cleaned["group"], ""))
            if parts:
                heading = " ".join(part for part in parts if part)
    page = Paginator(queryset, 12).get_page(request.GET.get("page"))
    noindex = catalog_should_noindex(cleaned if form.is_valid() else None)
    canonical_path = catalog_canonical_path(
        cleaned if form.is_valid() else None,
        page_number=page.number,
    )
    count = page.paginator.count
    if cleaned.get("q"):
        description = truncate_meta(
            f"نتایج جست‌وجو برای «{cleaned['q'].strip()}» در BENQ — {fa_digits(count)} آگهی."
        )
    elif brand_obj and cleaned.get("category"):
        description = truncate_meta(
            f"خرید {heading} از فروشگاه‌ها و فروشندگان BENQ — {fa_digits(count)} آگهی فعال."
        )
    elif cleaned.get("category"):
        description = truncate_meta(
            f"{heading} در BENQ؛ مقایسه قیمت و مشخصات آگهی‌های فعال — {fa_digits(count)} مورد."
        )
    else:
        description = truncate_meta(
            f"مرور آگهی‌های موبایل و لوازم جانبی در BENQ — {fa_digits(count)} آگهی منتشرشده."
        )
    crumbs = [("خانه", reverse("core:home")), ("آگهی‌ها", reverse("catalog:list"))]
    if cleaned.get("category"):
        cat_label = dict(PRODUCT_CATEGORIES).get(cleaned["category"], heading)
        crumbs.append(
            (
                cat_label,
                f"{reverse('catalog:list')}?category={cleaned['category']}",
            )
        )
    if brand_obj:
        crumbs.append((brand_obj.name, canonical_path if page.number == 1 else None))
    return render(
        request,
        "catalog/list.html",
        {
            "form": form,
            "page": page,
            "heading": heading,
            "seo_title": f"{heading} | BENQ",
            "seo_description": description,
            "seo_canonical": absolute_url(canonical_path),
            "seo_robots": "noindex, follow" if noindex else "index, follow, max-image-preview:large",
            "breadcrumbs": crumbs,
            "structured_data": [breadcrumb_schema(crumbs)],
        },
    )


def _visible_listing(request, slug):
    listing = get_object_or_404(
        Listing.objects.select_related("brand", "seller", "shop").prefetch_related("images"),
        slug=slug,
    )
    is_owner = request.user.is_authenticated and (
        request.user.pk == listing.seller_id or request.user.is_staff
    )
    if listing.status != Listing.Status.PUBLISHED and not is_owner:
        raise Http404()
    if (
        listing.seller_kind == Listing.SellerKind.SHOP
        and (listing.shop_id is None or listing.shop.status != Shop.Status.APPROVED)
        and not is_owner
    ):
        raise Http404()
    if not listing.seller.is_active and not is_owner:
        raise Http404()
    return listing


def _related_listings(listing, *, category, limit=12, prefer_brand=True):
    """Public listings for rails; same-brand first, then fill from the category."""
    base = Listing.objects.public().exclude(pk=listing.pk).filter(category=category)
    items = []
    seen = set()
    if prefer_brand:
        for row in base.filter(brand_id=listing.brand_id).order_by("-published_at", "-id")[:limit]:
            items.append(row)
            seen.add(row.pk)
    if len(items) < limit:
        for row in base.exclude(pk__in=seen).order_by("-published_at", "-id")[: limit - len(items)]:
            items.append(row)
    return items


def listing_detail(request, slug):
    listing = _visible_listing(request, slug)
    is_favorite = request.user.is_authenticated and Favorite.objects.filter(
        user=request.user, listing=listing
    ).exists()
    title = f"{listing.brand.name} {listing.model_name} | BENQ"
    description = truncate_meta(
        (listing.description or "").strip()
        or (
            f"خرید {listing.brand.name} {listing.model_name}"
            f"{f' {listing.storage_gb}GB' if listing.storage_gb else ''}"
            f" در {listing.city} با قیمت {fa_price(listing.price)} تومان از BENQ."
        )
    )
    canonical = absolute_url(listing.get_absolute_url())
    image_url = None
    if listing.primary_image and listing.primary_image.image:
        image_url = absolute_url(listing.primary_image.image.url)
    list_path = reverse("catalog:list")
    crumbs = [
        ("خانه", reverse("core:home")),
        ("آگهی‌ها", list_path),
        (
            listing.get_category_display(),
            f"{list_path}?category={listing.category}",
        ),
        (
            listing.brand.name,
            f"{list_path}?category={listing.category}&brand={listing.brand.slug}",
        ),
        (listing.model_name, None),
    ]
    robots = "index, follow, max-image-preview:large"
    if listing.status != Listing.Status.PUBLISHED:
        robots = "noindex, nofollow"
    similar_listings = _related_listings(listing, category=listing.category, limit=12)
    companion_category = (
        Listing.Category.ACCESSORY
        if listing.category == Listing.Category.PHONE
        else Listing.Category.PHONE
    )
    companion_listings = _related_listings(listing, category=companion_category, limit=12)
    return render(
        request,
        "catalog/detail.html",
        {
            "listing": listing,
            "is_favorite": is_favorite,
            "seller_rating": seller_rating_summary(listing.seller),
            "seller_reviews": recent_seller_reviews(listing.seller),
            "price_history_url": reverse("catalog:price_history", kwargs={"slug": listing.slug}),
            "similar_listings": similar_listings,
            "companion_listings": companion_listings,
            "seo_title": title,
            "seo_description": description,
            "seo_canonical": canonical,
            "seo_image": image_url,
            "seo_og_type": "product",
            "seo_twitter_card": "summary_large_image" if image_url else "summary",
            "seo_robots": robots,
            "structured_data": [
                product_schema(listing),
                breadcrumb_schema(crumbs),
            ],
        },
    )


def _jalali_label(value):
    local_value = timezone.localtime(value) if timezone.is_aware(value) else value
    jalali = jdatetime.datetime.fromgregorian(datetime=local_value.replace(tzinfo=None))
    return jalali.strftime("%Y/%m/%d · %H:%M").translate(DIGITS)


@require_GET
def listing_price_history(request, slug):
    """JSON price series for one listing only — never mixed with other products."""
    listing = _visible_listing(request, slug)
    range_key = (request.GET.get("range") or "30d").strip().lower()
    if range_key not in PRICE_HISTORY_RANGES:
        range_key = "30d"

    base_qs = ListingPriceHistory.objects.filter(listing_id=listing.pk).order_by(
        "recorded_at", "id"
    )
    delta = PRICE_HISTORY_RANGES[range_key]
    since = timezone.now() - delta if delta is not None else None
    qs = base_qs.filter(recorded_at__gte=since) if since is not None else base_qs

    points = list(qs.values_list("price", "recorded_at"))
    # Carry the last known price from before the range onto the chart as baseline.
    if since is not None:
        prior = (
            ListingPriceHistory.objects.filter(listing_id=listing.pk, recorded_at__lt=since)
            .order_by("-recorded_at", "-id")
            .values_list("price", "recorded_at")
            .first()
        )
        if prior is not None and (not points or points[0][0] != prior[0]):
            points = [prior] + points

    series = [
        {
            "price": int(price),
            "price_label": f"{fa_price(price)} تومان",
            "recorded_at": recorded_at.isoformat(),
            "label": _jalali_label(recorded_at),
        }
        for price, recorded_at in points
    ]

    prices = [item["price"] for item in series]
    current = int(listing.price)
    lowest = min(prices) if prices else current
    highest = max(prices) if prices else current
    first = prices[0] if prices else current
    change = current - first
    change_pct = float((Decimal(change) / Decimal(first) * 100).quantize(Decimal("0.1"))) if first else 0.0

    return JsonResponse(
        {
            "slug": listing.slug,
            "currency": "تومان",
            "range": range_key,
            "ranges": list(PRICE_HISTORY_RANGES.keys()),
            "has_history": bool(series),
            "empty_message": "هنوز تاریخچه قیمتی موجود نیست.",
            "current": current,
            "current_label": f"{fa_price(current)} تومان",
            "lowest": lowest,
            "lowest_label": f"{fa_price(lowest)} تومان",
            "highest": highest,
            "highest_label": f"{fa_price(highest)} تومان",
            "change": change,
            "change_label": f"{fa_price(abs(change))} تومان",
            "change_pct": change_pct,
            "change_pct_label": fa_digits(f"{abs(change_pct):.1f}"),
            "direction": "up" if change > 0 else "down" if change < 0 else "flat",
            "points": series,
        }
    )


@login_required
@require_POST
def favorite_toggle(request, slug):
    listing = _visible_listing(request, slug)
    if listing.seller_id == request.user.pk:
        messages.error(request, "نمی‌توانید آگهی خودتان را به علاقه‌مندی‌ها اضافه کنید.")
        return redirect(listing)
    favorite, created = Favorite.objects.get_or_create(user=request.user, listing=listing)
    if created:
        messages.success(request, "به علاقه‌مندی‌ها اضافه شد.")
    else:
        favorite.delete()
        messages.info(request, "از علاقه‌مندی‌ها حذف شد.")
    return redirect(listing)


@login_required
def favorite_list(request):
    favorites = (
        Favorite.objects.filter(user=request.user, listing__in=Listing.objects.public())
        .select_related("listing__brand", "listing__seller", "listing__shop")
        .prefetch_related("listing__images")
        .order_by("-created_at", "-id")
    )
    page = Paginator(favorites, 12).get_page(request.GET.get("page"))
    return render(request, "catalog/favorites.html", {"page": page})


def _shop_for_posting(user):
    shop = user.owned_shop()
    if shop is None:
        return None, redirect("shops:edit")
    if shop.status == Shop.Status.BLOCKED:
        return None, None
    return shop, None


@login_required
def listing_create(request):
    user = request.user
    if user.role == User.Role.BUYER:
        return render(request, "catalog/become_seller.html")
    shop = None
    if user.role == User.Role.SHOP:
        shop, response = _shop_for_posting(user)
        if shop is None and response is not None:
            messages.info(request, "اول صفحه فروشگاه را تکمیل کنید.")
            return response
        if shop is None:
            messages.error(request, "فروشگاه مسدود است و امکان ثبت آگهی ندارد.")
            return redirect("accounts:profile")
    form = ListingForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        image_error = validate_uploaded_images(request.FILES.getlist("images"))
        if image_error:
            form.add_error(None, image_error)
        else:
            with transaction.atomic():
                listing = form.save(commit=False)
                listing.seller = user
                listing.is_featured = False
                listing.status = Listing.Status.PENDING
                listing.published_at = None
                if user.role == User.Role.SHOP:
                    listing.seller_kind = Listing.SellerKind.SHOP
                    listing.shop = shop
                else:
                    listing.seller_kind = Listing.SellerKind.PERSONAL
                    listing.shop = None
                listing.slug = temporary_listing_slug()
                listing.save()
                assign_listing_slug(listing)
                listing.save(update_fields=["slug"])
                attach_images(listing, request.FILES.getlist("images"))
            messages.success(request, "آگهی ثبت شد و پس از بررسی مدیریت منتشر می‌شود.")
            return redirect("catalog:mine")
    return render(request, "catalog/form.html", {"form": form, "title": "ثبت آگهی"})


@login_required
def listing_edit(request, slug):
    listing = get_object_or_404(Listing, slug=slug, seller=request.user)
    form = ListingForm(request.POST or None, instance=listing)
    if request.method == "POST" and form.is_valid():
        image_error = validate_uploaded_images(request.FILES.getlist("images"))
        if image_error:
            form.add_error(None, image_error)
        else:
            with transaction.atomic():
                listing = form.save(commit=False)
                if listing.status in {Listing.Status.PUBLISHED, Listing.Status.REJECTED, Listing.Status.SOLD}:
                    listing.status = Listing.Status.PENDING
                    listing.published_at = None
                    listing.is_featured = False
                listing.save()
                for image_id in request.POST.getlist("delete_image"):
                    image = listing.images.filter(pk=image_id).first()
                    if image:
                        image.delete()
                attach_images(listing, request.FILES.getlist("images"))
            messages.success(request, "تغییرها ذخیره شد. آگهی ویرایش‌شده دوباره بررسی می‌شود.")
            return redirect("catalog:mine")
    return render(
        request,
        "catalog/form.html",
        {"form": form, "title": "ویرایش آگهی", "listing": listing},
    )


@login_required
@require_POST
def listing_delete(request, slug):
    listing = get_object_or_404(Listing, slug=slug, seller=request.user)
    listing.delete()
    messages.success(request, "آگهی حذف شد.")
    return redirect("catalog:mine")


@login_required
@require_POST
def listing_mark_sold(request, slug):
    listing = get_object_or_404(Listing, slug=slug, seller=request.user)
    if listing.status != Listing.Status.PUBLISHED:
        messages.error(request, "فقط آگهی منتشرشده را می‌توان فروخته‌شده ثبت کرد.")
        return redirect("catalog:mine")
    listing.status = Listing.Status.SOLD
    listing.is_featured = False
    listing.save(update_fields=["status", "is_featured", "updated_at"])
    messages.success(request, "آگهی به‌عنوان فروخته‌شده ثبت شد و از نتایج جست‌وجو حذف می‌شود.")
    return redirect("catalog:mine")


DASHBOARD_TABS = [
    ("all", "همه آگهی‌ها"),
    ("published", "منتشر شده"),
    ("pending", "در انتظار بررسی"),
    ("rejected", "رد شده"),
    ("sold", "فروخته شده"),
    ("draft", "پیش‌نویس"),
]


@login_required
def my_listings(request):
    user = request.user
    base = Listing.objects.filter(seller=user)

    status_counts = dict(base.values("status").annotate(total=Count("id")).values_list("status", "total"))
    tab_keys = {key for key, _label in DASHBOARD_TABS}
    active = request.GET.get("status", "all")
    if active not in tab_keys:
        active = "all"

    stats = []
    for key, label in DASHBOARD_TABS:
        if key == "all":
            count = sum(status_counts.values())
        else:
            count = status_counts.get(key, 0)
        stats.append({"key": key, "label": label, "count": count})

    listings = base if active == "all" else base.filter(status=active)
    listings = (
        listings.select_related("brand", "shop")
        .annotate(conversation_count=Count("conversations", distinct=True))
        .order_by("-created_at")
    )

    shop = user.owned_shop() if user.role == User.Role.SHOP else None
    return render(
        request,
        "catalog/mine.html",
        {"listings": listings, "stats": stats, "active": active, "shop": shop},
    )
