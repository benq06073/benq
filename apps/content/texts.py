"""Editable site texts.

Each key has a built-in default, so the site renders correctly with an empty database.
Staff override a text from the management panel; an override is stored as a SiteText row.
"""

from django.core.cache import cache

CACHE_KEY = "content:site-texts"
CACHE_TIMEOUT = 60

# key -> (label, default, max_length, multiline)
SITE_TEXTS = {
    "site_announcement": ("اعلان بالای سایت (خالی یعنی نمایش داده نشود)", "", 200, False),
    "home_hero_kicker": ("صفحه اصلی: عبارت کوچک بالای تیتر", "بازار تخصصی موبایل کارکرده", 80, False),
    "home_hero_title": ("صفحه اصلی: تیتر", "گوشی مطمئن، معامله شفاف", 80, False),
    "home_hero_lead": (
        "صفحه اصلی: توضیح زیر تیتر",
        "BENQ آگهی‌های شخصی و ویترین فروشگاه‌های موبایل را در یک بازار جمع می‌کند؛ "
        "با مشخصات یکسان، قیمت مشخص و بررسی پیش از انتشار.",
        300,
        True,
    ),
    "home_shipping_title": ("صفحه اصلی: عنوان کارت ارسال", "ارسال سریع", 60, False),
    "home_shipping_text": (
        "صفحه اصلی: متن کارت ارسال",
        "هماهنگی ارسال مستقیم با فروشنده انجام می‌شود و BENQ واسط حمل نیست.",
        200,
        True,
    ),
    "footer_about": (
        "پاورقی: معرفی کوتاه",
        "بازار خرید و فروش گوشی کارکرده برای آگهی شخصی و فروشگاه موبایل.",
        200,
        True,
    ),
    "footer_email": ("پاورقی: ایمیل تماس", "hello@benq.ir", 80, False),
    "footer_support": ("پاورقی: توضیح پشتیبانی", "پشتیبانی از داخل حساب کاربری", 120, False),
}


def default_for(key):
    return SITE_TEXTS[key][1]


def _overrides():
    data = cache.get(CACHE_KEY)
    if data is None:
        from apps.content.models import SiteText

        data = dict(SiteText.objects.values_list("key", "value"))
        cache.set(CACHE_KEY, data, CACHE_TIMEOUT)
    return data


def get_text(key):
    if key not in SITE_TEXTS:
        return ""
    value = _overrides().get(key)
    return value if value else default_for(key)


def clear_cache():
    cache.delete(CACHE_KEY)
