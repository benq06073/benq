"""Numbers shown on the panel dashboard."""

from datetime import datetime, time, timedelta

from django.db.models import Count, Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Listing
from apps.orders.models import STALE_PAYMENT_AFTER, Order, OrderItem, Payment, SellerReview
from apps.panel import reports
from apps.panel.models import AuditLog
from apps.panel.services import pending_order_listing_ids
from apps.shops.models import Shop

# Friendly Persian labels for audit action codes, used by the dashboard activity feed.
ACTION_LABELS = {
    "product.create": "ساخت محصول",
    "product.update": "ویرایش محصول",
    "product.delete": "حذف محصول",
    "product.approve": "تأیید محصول",
    "product.reject": "رد محصول",
    "product.hide": "پنهان‌کردن محصول",
    "product.feature": "ویژه‌کردن محصول",
    "product.unfeature": "برداشتن ویژه محصول",
    "inventory.update": "به‌روزرسانی موجودی و قیمت",
    "inventory.bulk": "عملیات گروهی موجودی",
    "order.shipping": "به‌روزرسانی ارسال سفارش",
    "order.cancel": "لغو سفارش",
    "order.refund": "ثبت بازپرداخت سفارش",
    "order.note": "یادداشت سفارش",
    "user.activate": "فعال‌کردن کاربر",
    "user.deactivate": "غیرفعال‌کردن کاربر",
    "user.role": "تغییر نقش کاربر",
    "user.staff_on": "دادن دسترسی مدیریت",
    "user.staff_off": "برداشتن دسترسی مدیریت",
    "shop.status": "تغییر وضعیت فروشگاه",
    "payment.reverify": "استعلام مجدد پرداخت",
    "coupon.create": "ساخت کد تخفیف",
    "coupon.update": "ویرایش کد تخفیف",
    "coupon.enable": "فعال‌کردن کد تخفیف",
    "coupon.disable": "غیرفعال‌کردن کد تخفیف",
    "coupon.delete": "حذف کد تخفیف",
    "review.hide": "پنهان‌کردن نظر",
    "review.show": "نمایش نظر",
    "review.delete": "حذف نظر",
    "banner.create": "ساخت بنر",
    "banner.update": "ویرایش بنر",
    "banner.enable": "فعال‌کردن بنر",
    "banner.disable": "غیرفعال‌کردن بنر",
    "banner.delete": "حذف بنر",
    "texts.update": "ویرایش متن‌های سایت",
    "report.export": "خروجی گزارش فروش",
}


def action_label(code):
    if code in ACTION_LABELS:
        return ACTION_LABELS[code]
    if code.startswith("product.images."):
        return "مدیریت تصاویر محصول"
    return code


def _local_midnight(day):
    return timezone.make_aware(datetime.combine(day, time.min))


WEEKDAY_NAMES = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]  # jdatetime weekday(): Sat=0

ACTIVITY_ICONS = {
    "product": "box",
    "inventory": "stack",
    "order": "cart",
    "user": "users",
    "shop": "store",
    "payment": "card",
    "coupon": "tag",
    "review": "star",
    "banner": "image",
    "texts": "text",
    "report": "chart",
}


def _activity_icon(action):
    return ACTIVITY_ICONS.get(action.split(".")[0], "list")


def _delta_pct(current, previous):
    """Percent change vs the previous period; None when there is no baseline to compare with."""
    if not previous:
        return None
    return round((current - previous) / previous * 100)


def _compact_money(value):
    """Short axis label, e.g. ۱٫۷ میلیارد / ۱۲۵ میلیون / ۴۰ هزار / ۰."""
    value = int(value)
    for threshold, suffix in ((1_000_000_000, "میلیارد"), (1_000_000, "میلیون"), (1_000, "هزار")):
        if value >= threshold:
            text = f"{value / threshold:.1f}".rstrip("0").rstrip(".").replace(".", "٫")
            return f"{reports.to_fa(text)} {suffix}"
    return reports.to_fa(value)


def _row_net(row):
    return row["net"] if isinstance(row, dict) else row.net


def _chart_ticks(rows):
    """Five y-axis labels (max → 0) matching the chart gridlines."""
    best = max((_row_net(row) for row in rows), default=0)
    return [_compact_money(round(best * fraction)) for fraction in (1, 0.75, 0.5, 0.25, 0)]


def _weekly_rows(now):
    """Net sales for the last 8 weeks (7-day buckets ending today), oldest first."""
    today_start = _local_midnight(now.date())
    rows = []
    for weeks_ago in range(7, -1, -1):
        end = today_start - timedelta(days=7 * weeks_ago - 1)
        start = end - timedelta(days=7)
        totals = reports.period_totals(start, end)
        jalali = reports.to_jalali(start)
        rows.append(
            {
                "label": f"{reports.to_fa(jalali.day)} {reports.MONTH_NAMES[jalali.month - 1]}",
                "net": totals["net"],
                "orders": totals["orders"],
                "pct": 0,
            }
        )
    best = max((row["net"] for row in rows), default=0)
    for row in rows:
        row["pct"] = round(row["net"] / best * 100) if best else 0
    return rows


def dashboard_context():
    now = timezone.localtime()
    today = _local_midnight(now.date())
    tomorrow = today + timedelta(days=1)
    jalali = reports.jalali_today()
    month_start = reports.jalali_start(jalali.year, jalali.month)
    next_year, next_month = reports.next_month(jalali.year, jalali.month)
    month_end = reports.jalali_start(next_year, next_month)
    year_start = reports.jalali_start(jalali.year)
    year_end = reports.jalali_start(jalali.year + 1)
    since_30 = now - timedelta(days=30)

    sales = [
        {"label": "امروز", **reports.period_totals(today, tomorrow)},
        {"label": f"{reports.MONTH_NAMES[jalali.month - 1]} {reports.to_fa(jalali.year)}", **reports.period_totals(month_start, month_end)},
        {"label": f"سال {reports.to_fa(jalali.year)}", **reports.period_totals(year_start, year_end)},
    ]
    # Change vs the previous equal period (yesterday / last month / last year), for KPI deltas.
    prev_month_ref = (jalali.year - 1, 12) if jalali.month == 1 else (jalali.year, jalali.month - 1)
    prev_month_totals = reports.period_totals(reports.jalali_start(*prev_month_ref), month_start)
    yesterday_totals = reports.period_totals(today - timedelta(days=1), today)
    prev_year_totals = reports.period_totals(reports.jalali_start(jalali.year - 1), year_start)
    sales[0].update(delta_pct=_delta_pct(sales[0]["net"], yesterday_totals["net"]), delta_label="نسبت به دیروز")
    sales[1].update(
        delta_pct=_delta_pct(sales[1]["net"], prev_month_totals["net"]),
        delta_label="نسبت به ماه قبل",
        orders_delta_pct=_delta_pct(sales[1]["orders"], prev_month_totals["orders"]),
    )
    sales[2].update(delta_pct=_delta_pct(sales[2]["net"], prev_year_totals["net"]), delta_label="نسبت به سال قبل")
    for entry in sales:
        entry["delta_abs"] = abs(entry["delta_pct"]) if entry["delta_pct"] is not None else None
    sales[1]["orders_delta_abs"] = abs(sales[1]["orders_delta_pct"]) if sales[1]["orders_delta_pct"] is not None else None
    today_label = (
        f"{WEEKDAY_NAMES[jalali.weekday()]} {reports.to_fa(jalali.day)} "
        f"{reports.MONTH_NAMES[jalali.month - 1]} {reports.to_fa(jalali.year)}"
    )

    listing_counts = dict(Listing.objects.values("status").annotate(total=Count("id")).values_list("status", "total"))
    attention = [
        {
            "label": "آگهی در انتظار تأیید",
            "count": listing_counts.get(Listing.Status.PENDING, 0),
            "url": "panel:products",
            "query": "?status=pending",
        },
        {
            "label": "فروشگاه در انتظار تأیید",
            "count": Shop.objects.filter(status=Shop.Status.PENDING).count(),
            "url": "panel:shops",
            "query": "?status=pending",
        },
        {
            "label": "سفارش آماده ارسال",
            "count": Order.objects.filter(
                status=Order.Status.PAID,
                shipping_status__in=[Order.ShippingStatus.PENDING, Order.ShippingStatus.PROCESSING],
            ).count(),
            "url": "panel:orders",
            "query": "?status=paid&shipping=pending",
        },
        {
            "label": "سفارش نیازمند بررسی (بازپرداخت)",
            "count": Order.objects.filter(status=Order.Status.CONFLICT).count(),
            "url": "panel:orders",
            "query": "?status=conflict",
        },
        {
            "label": "پرداخت معلق بیش از ۳۰ دقیقه",
            "count": Payment.objects.filter(
                status=Payment.Status.PENDING, created_at__lt=now - STALE_PAYMENT_AFTER
            ).count(),
            "url": "panel:payments",
            "query": "?status=pending",
        },
    ]

    series = reports.last_days_series(30)

    # Order pipeline: every current order/shipping state, with links to the filtered list.
    order_counts = dict(Order.objects.values("status").annotate(total=Count("id")).values_list("status", "total"))
    paid_orders = Order.objects.filter(status=Order.Status.PAID)
    shipping_counts = dict(
        paid_orders.values("shipping_status").annotate(total=Count("id")).values_list("shipping_status", "total")
    )
    order_pipeline = [
        {"label": "در انتظار پرداخت", "count": order_counts.get(Order.Status.PENDING_PAYMENT, 0), "query": "?status=pending_payment"},
        {"label": "پرداخت‌شده", "count": order_counts.get(Order.Status.PAID, 0), "query": "?status=paid"},
        {"label": "آماده ارسال", "count": shipping_counts.get(Order.ShippingStatus.PENDING, 0), "query": "?status=paid&shipping=pending"},
        {"label": "در حال آماده‌سازی", "count": shipping_counts.get(Order.ShippingStatus.PROCESSING, 0), "query": "?status=paid&shipping=processing"},
        {"label": "ارسال‌شده", "count": shipping_counts.get(Order.ShippingStatus.SHIPPED, 0), "query": "?status=paid&shipping=shipped"},
        {"label": "تحویل‌شده", "count": shipping_counts.get(Order.ShippingStatus.DELIVERED, 0), "query": "?status=paid&shipping=delivered"},
        {"label": "نیازمند بررسی", "count": order_counts.get(Order.Status.CONFLICT, 0), "query": "?status=conflict"},
        {"label": "بازپرداخت‌شده", "count": order_counts.get(Order.Status.REFUNDED, 0), "query": "?status=refunded"},
    ]
    pipeline_max = max((row["count"] for row in order_pipeline), default=0)
    for row in order_pipeline:
        row["pct"] = round(row["count"] / pipeline_max * 100) if pipeline_max else 0

    # Inventory distribution. "Available" excludes listings reserved by an unpaid order.
    reserved_ids = pending_order_listing_ids()
    reserved_count = Listing.objects.filter(status=Listing.Status.PUBLISHED, pk__in=reserved_ids).count() if reserved_ids else 0
    published_count = listing_counts.get(Listing.Status.PUBLISHED, 0)
    inventory_summary = [
        {"label": "موجود و قابل خرید", "count": published_count - reserved_count, "url": "panel:inventory", "query": "?stock=available"},
        {"label": "رزرو (در انتظار پرداخت)", "count": reserved_count, "url": "panel:inventory", "query": "?stock=reserved"},
        {"label": "در انتظار تأیید", "count": listing_counts.get(Listing.Status.PENDING, 0), "url": "panel:products", "query": "?status=pending"},
        {"label": "پیش‌نویس / پنهان", "count": listing_counts.get(Listing.Status.DRAFT, 0), "url": "panel:inventory", "query": "?stock=inactive"},
        {"label": "ردشده", "count": listing_counts.get(Listing.Status.REJECTED, 0), "url": "panel:products", "query": "?status=rejected"},
        {"label": "فروخته‌شده", "count": listing_counts.get(Listing.Status.SOLD, 0), "url": "panel:inventory", "query": "?stock=sold"},
    ]
    inventory_max = max((row["count"] for row in inventory_summary), default=0)
    for row in inventory_summary:
        row["pct"] = round(row["count"] / inventory_max * 100) if inventory_max else 0

    # Financial summary for the current Jalali month, from orders and gateway payments.
    month_report = reports.build_report("monthly", jalali.year)
    current_month = month_report.rows[jalali.month - 1]
    current_month.is_current = True  # highlighted in the KPI sparkline
    finance_totals = current_month
    payment_rows = {
        row["status"]: row
        for row in Payment.objects.filter(created_at__gte=month_start, created_at__lt=month_end)
        .values("status")
        .annotate(count=Count("id"), amount=Sum("amount"))
    }
    succeeded = payment_rows.get(Payment.Status.SUCCEEDED, {})
    finance = {
        "month_label": f"{reports.MONTH_NAMES[jalali.month - 1]} {reports.to_fa(jalali.year)}",
        "gross": finance_totals.gross,
        "discount": finance_totals.discount,
        "net": finance_totals.net,
        "refunded": finance_totals.refunded,
        "orders": finance_totals.orders,
        "items": finance_totals.items,
        "aov": finance_totals.net // finance_totals.orders if finance_totals.orders else 0,
        "payments_succeeded_count": succeeded.get("count", 0),
        "payments_succeeded_amount": int(succeeded.get("amount") or 0),
        "current_month_net": current_month.net,
    }

    # Best-selling models (order-item title snapshots survive listing edits/deletes).
    top_models = list(
        OrderItem.objects.filter(order__status=Order.Status.PAID, order__paid_at__gte=since_30)
        .values("title")
        .annotate(count=Count("id"), revenue=Sum("price"))
        .order_by("-revenue", "-count")[:5]
    )
    for row in top_models:  # representative photo, when a linked listing with images still exists
        item = (
            OrderItem.objects.filter(
                title=row["title"], listing__isnull=False, order__status=Order.Status.PAID, order__paid_at__gte=since_30
            )
            .select_related("listing")
            .order_by("-order__paid_at")
            .first()
        )
        image = item.listing.primary_image if item is not None else None
        row["image_url"] = image.image.url if image is not None else ""

    weekly_rows = _weekly_rows(now)

    recent_activities = [
        {
            "label": action_label(entry.action),
            "actor": entry.actor_label,
            "summary": entry.summary,
            "created_at": entry.created_at,
            "icon": _activity_icon(entry.action),
        }
        for entry in AuditLog.objects.select_related("actor").order_by("-created_at", "-id")[:8]
    ]

    return {
        "sales": sales,
        "today_label": today_label,
        "weekly_rows": weekly_rows,
        "daily_ticks": _chart_ticks(series),
        "monthly_ticks": _chart_ticks(month_report.rows),
        "weekly_ticks": _chart_ticks(weekly_rows),
        "attention": attention,
        "series": series,
        "series_from": series[0].label,
        "series_to": series[-1].label,
        "monthly_rows": month_report.rows,
        "monthly_title": month_report.title,
        "order_pipeline": order_pipeline,
        "inventory_summary": inventory_summary,
        "finance": finance,
        "top_models": top_models,
        "recent_activities": recent_activities,
        "top_brands": reports.top_brands(since_30),
        "top_sellers": reports.top_sellers(since_30),
        "recent_orders": Order.objects.select_related("buyer").order_by("-created_at")[:8],
        "counters": [
            {"label": "کاربران", "value": User.objects.count()},
            {"label": "عضو جدید ۷ روز اخیر", "value": User.objects.filter(date_joined__gte=now - timedelta(days=7)).count()},
            {"label": "آگهی منتشرشده", "value": listing_counts.get(Listing.Status.PUBLISHED, 0)},
            {"label": "آگهی فروخته‌شده", "value": listing_counts.get(Listing.Status.SOLD, 0)},
            {"label": "نظرهای پنهان", "value": SellerReview.objects.filter(is_visible=False).count()},
        ],
    }
