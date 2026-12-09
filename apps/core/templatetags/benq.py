import re
from decimal import Decimal, InvalidOperation

import jdatetime
from django import template
from django.utils import timezone
from django.utils.html import format_html

register = template.Library()
DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


@register.filter
def fa_digits(value):
    return str(value).translate(DIGITS)


@register.filter
def fa_price(value):
    try:
        number = int(Decimal(value))
    except (InvalidOperation, TypeError, ValueError):
        return value
    return f"{number:,}".translate(DIGITS)


@register.filter
def ago(value):
    if not value:
        return ""
    seconds = int((timezone.now() - value).total_seconds())
    if seconds < 60:
        return "لحظاتی پیش"
    minutes = seconds // 60
    if minutes < 60:
        return f"{fa_digits(minutes)} دقیقه پیش"
    hours = minutes // 60
    if hours < 24:
        return f"{fa_digits(hours)} ساعت پیش"
    days = hours // 24
    if days < 30:
        return f"{fa_digits(days)} روز پیش"
    return fa_datetime(value)


@register.filter
def fa_datetime(value):
    if not value:
        return ""
    local_value = timezone.localtime(value) if timezone.is_aware(value) else value
    jalali = jdatetime.datetime.fromgregorian(datetime=local_value.replace(tzinfo=None))
    return jalali.strftime("%Y/%m/%d · %H:%M").translate(DIGITS)


@register.filter
def stars(value):
    """Five-star display; fractional values (averages) fill the last star partially."""
    try:
        rating = max(0.0, min(5.0, float(value)))
    except (TypeError, ValueError):
        rating = 0.0
    label = f"{rating:.1f}".rstrip("0").rstrip(".")
    return format_html(
        '<span class="stars" style="--fill: {}%" role="img" aria-label="{} از ۵"></span>',
        f"{rating / 5 * 100:.1f}",
        fa_digits(label),
    )


@register.filter
def safe_hex(value):
    text = str(value or "")
    if HEX_RE.fullmatch(text):
        return text
    return "#1c1c1e"


@register.simple_tag(takes_context=True)
def page_query(context, **kwargs):
    params = context["request"].GET.copy()
    for key, value in kwargs.items():
        if value in (None, ""):
            params.pop(key, None)
        else:
            params[key] = value
    encoded = params.urlencode()
    return f"?{encoded}" if encoded else "?"
