"""Sales reporting on the Jalali calendar.

Revenue counts orders in PAID status by `paid_at`. Refunded orders are reported separately
(by the same `paid_at` period) so they never inflate net sales. Rows are bucketed in Python
because SQL cannot group by Jalali month; the queried range is bounded (one month, year or 5 years).
"""

import csv
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

import jdatetime
from django.db.models import Count, Sum
from django.utils import timezone

from apps.orders.models import Order, OrderItem

MONTH_NAMES = [
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
]  # fmt: skip

YEARLY_SPAN = 5
KINDS = (("daily", "روزانه"), ("monthly", "ماهانه"), ("yearly", "سالانه"))


def to_fa(value):
    return str(value).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def jalali_start(year, month=1, day=1):
    """Aware datetime for local midnight of a Jalali date."""
    gregorian = jdatetime.date(year, month, day).togregorian()
    return timezone.make_aware(datetime.combine(gregorian, time.min))


def next_month(year, month):
    return (year + 1, 1) if month == 12 else (year, month + 1)


def days_in_month(year, month):
    ny, nm = next_month(year, month)
    # Compare plain dates (not aware datetimes) so a daylight-saving shift can never change the count.
    return (jdatetime.date(ny, nm, 1).togregorian() - jdatetime.date(year, month, 1).togregorian()).days


def jalali_today():
    return jdatetime.datetime.fromgregorian(datetime=timezone.localtime().replace(tzinfo=None))


def to_jalali(moment):
    return jdatetime.datetime.fromgregorian(datetime=timezone.localtime(moment).replace(tzinfo=None))


@dataclass
class Row:
    label: str
    key: tuple = ()
    orders: int = 0
    items: int = 0
    gross: int = 0
    discount: int = 0
    net: int = 0
    refunded: int = 0
    pct: int = 0  # bar height 0..100, relative to the best period


@dataclass
class Report:
    kind: str
    title: str
    rows: list = field(default_factory=list)
    totals: Row = None


def _collect(start, end):
    paid = (
        Order.objects.filter(status=Order.Status.PAID, paid_at__gte=start, paid_at__lt=end)
        .annotate(item_count=Count("items"))
        .values_list("paid_at", "total", "discount_amount", "item_count")
    )
    refunded = Order.objects.filter(status=Order.Status.REFUNDED, paid_at__gte=start, paid_at__lt=end).values_list(
        "paid_at", "total"
    )
    return paid, refunded


def _fill(rows_by_key, paid, refunded, key_of):
    for paid_at, total, discount, item_count in paid:
        row = rows_by_key.get(key_of(to_jalali(paid_at)))
        if row is None:
            continue
        row.orders += 1
        row.items += item_count
        row.net += int(total)
        row.discount += int(discount)
        row.gross += int(total) + int(discount)
    for paid_at, total in refunded:
        row = rows_by_key.get(key_of(to_jalali(paid_at)))
        if row is not None:
            row.refunded += int(total)


def _finish(report):
    totals = Row(label="جمع کل")
    for row in report.rows:
        totals.orders += row.orders
        totals.items += row.items
        totals.gross += row.gross
        totals.discount += row.discount
        totals.net += row.net
        totals.refunded += row.refunded
    best = max((row.net for row in report.rows), default=0)
    for row in report.rows:
        row.pct = round(row.net / best * 100) if best else 0
    report.totals = totals
    return report


def build_report(kind, year, month=1):
    """Return a Report for one Jalali month (daily), year (monthly) or the 5 years ending at `year` (yearly)."""
    if kind == "daily":
        start = jalali_start(year, month)
        end = jalali_start(*next_month(year, month))
        rows = [Row(label=to_fa(day), key=(day,)) for day in range(1, days_in_month(year, month) + 1)]
        key_of = lambda j: (j.day,)  # noqa: E731
        title = f"فروش روزانه {MONTH_NAMES[month - 1]} {to_fa(year)}"
    elif kind == "monthly":
        start, end = jalali_start(year), jalali_start(year + 1)
        rows = [Row(label=MONTH_NAMES[m - 1], key=(m,)) for m in range(1, 13)]
        key_of = lambda j: (j.month,)  # noqa: E731
        title = f"فروش ماهانه سال {to_fa(year)}"
    elif kind == "yearly":
        first = year - YEARLY_SPAN + 1
        start, end = jalali_start(first), jalali_start(year + 1)
        rows = [Row(label=to_fa(y), key=(y,)) for y in range(first, year + 1)]
        key_of = lambda j: (j.year,)  # noqa: E731
        title = f"فروش سالانه {to_fa(first)} تا {to_fa(year)}"
    else:
        raise ValueError(kind)

    report = Report(kind=kind, title=title, rows=rows)
    paid, refunded = _collect(start, end)
    _fill({row.key: row for row in rows}, paid, refunded, key_of)
    return _finish(report)


def csv_response_rows(report):
    """Header + rows for CSV export. Numbers only, so no spreadsheet formula injection from data."""
    yield ["دوره", "تعداد سفارش", "تعداد اقلام", "فروش ناخالص (تومان)", "تخفیف (تومان)", "فروش خالص (تومان)", "بازپرداخت (تومان)"]
    for row in [*report.rows, report.totals]:
        yield [row.label, row.orders, row.items, row.gross, row.discount, row.net, row.refunded]


def write_csv(report, stream):
    writer = csv.writer(stream)
    for line in csv_response_rows(report):
        writer.writerow(line)


def write_xlsx(report, stream):
    """Styled Excel workbook: title, summary block and the period table (real numbers, RTL sheet)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    lagoon = "115E59"
    lagoon_soft = "E7F3F1"
    paper = "F7F3EC"
    line = Side(style="thin", color="D8D2C4")
    border = Border(left=line, right=line, top=line, bottom=line)
    money = "#,##0"

    wb = Workbook()
    ws = wb.active
    ws.title = "گزارش فروش"
    ws.sheet_view.rightToLeft = True
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "1:1"

    # Title block
    ws.merge_cells("A1:G1")
    title_cell = ws["A1"]
    title_cell.value = f"BENQ — {report.title}"
    title_cell.font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    title_cell.fill = PatternFill("solid", fgColor=lagoon)
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30

    today = jalali_today()
    ws.merge_cells("A2:G2")
    meta = ws["A2"]
    meta.value = f"تاریخ تهیه گزارش: {to_fa(today.day)} {MONTH_NAMES[today.month - 1]} {to_fa(today.year)}"
    meta.font = Font(name="Calibri", size=10, color="5C6B73")
    meta.alignment = Alignment(horizontal="right")

    # Summary block
    totals = report.totals
    summary = [
        ("فروش خالص (تومان)", totals.net),
        ("فروش ناخالص (تومان)", totals.gross),
        ("تخفیف (تومان)", totals.discount),
        ("بازپرداخت‌شده (تومان)", totals.refunded),
        ("تعداد سفارش", totals.orders),
        ("تعداد اقلام", totals.items),
        ("میانگین مبلغ سفارش (تومان)", totals.net // totals.orders if totals.orders else 0),
    ]
    row_no = 4
    ws.cell(row=row_no, column=1, value="خلاصه گزارش").font = Font(name="Calibri", size=12, bold=True, color=lagoon)
    for label, value in summary:
        row_no += 1
        label_cell = ws.cell(row=row_no, column=1, value=label)
        label_cell.font = Font(name="Calibri", size=11, bold=True)
        label_cell.alignment = Alignment(horizontal="right")
        value_cell = ws.cell(row=row_no, column=2, value=int(value))
        value_cell.number_format = money
        value_cell.font = Font(name="Calibri", size=11)
        value_cell.alignment = Alignment(horizontal="left")

    # Period table
    header_row = row_no + 2
    headers = ["دوره", "تعداد سفارش", "تعداد اقلام", "فروش ناخالص (تومان)", "تخفیف (تومان)", "فروش خالص (تومان)", "بازپرداخت (تومان)"]
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col, value=header)
        cell.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=lagoon)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    ws.row_dimensions[header_row].height = 24

    body_start = header_row + 1
    for index, row in enumerate([*report.rows, report.totals]):
        r = body_start + index
        is_total = index == len(report.rows)
        values = [row.label, row.orders, row.items, row.gross, row.discount, row.net, row.refunded]
        for col, value in enumerate(values, start=1):
            cell = ws.cell(row=r, column=col, value=value)
            cell.border = border
            cell.font = Font(name="Calibri", size=11, bold=is_total)
            cell.alignment = Alignment(horizontal="right" if col == 1 else "center")
            if col > 1:
                cell.number_format = money
            if is_total:
                cell.fill = PatternFill("solid", fgColor=lagoon_soft)
            elif index % 2 == 1:
                cell.fill = PatternFill("solid", fgColor=paper)

    ws.freeze_panes = ws.cell(row=body_start, column=1)
    for col, width in enumerate([22, 15, 13, 22, 18, 22, 20], start=1):
        ws.column_dimensions[get_column_letter(col)].width = width

    wb.save(stream)


def period_totals(start, end):
    data = Order.objects.filter(status=Order.Status.PAID, paid_at__gte=start, paid_at__lt=end).aggregate(
        orders=Count("id"), net=Sum("total")
    )
    return {"orders": data["orders"] or 0, "net": int(data["net"] or 0)}


def last_days_series(days=30):
    """Net sales for each of the last `days` local days (oldest first), for the dashboard chart."""
    today = timezone.localtime().date()
    first = today - timedelta(days=days - 1)
    start = timezone.make_aware(datetime.combine(first, time.min))
    end = start + timedelta(days=days)
    rows = {first + timedelta(days=i): Row(label="") for i in range(days)}
    for paid_at, total in Order.objects.filter(
        status=Order.Status.PAID, paid_at__gte=start, paid_at__lt=end
    ).values_list("paid_at", "total"):
        row = rows.get(timezone.localtime(paid_at).date())
        if row is not None:
            row.orders += 1
            row.net += int(total)
    series = []
    best = max((row.net for row in rows.values()), default=0)
    for day, row in rows.items():
        jalali = jdatetime.date.fromgregorian(date=day)
        row.label = f"{to_fa(jalali.day)} {MONTH_NAMES[jalali.month - 1]}"
        row.pct = round(row.net / best * 100) if best else 0
        series.append(row)
    return series


def top_brands(since, limit=5):
    return list(
        OrderItem.objects.filter(order__status=Order.Status.PAID, order__paid_at__gte=since, listing__isnull=False)
        .values("listing__brand__name")
        .annotate(count=Count("id"), revenue=Sum("price"))
        .order_by("-revenue", "-count")[:limit]
    )


def top_sellers(since, limit=5):
    return list(
        OrderItem.objects.filter(order__status=Order.Status.PAID, order__paid_at__gte=since, seller__isnull=False)
        .values("seller_id", "seller__phone", "seller__first_name", "seller__last_name")
        .annotate(count=Count("id"), revenue=Sum("price"))
        .order_by("-revenue", "-count")[:limit]
    )
