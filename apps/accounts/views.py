import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.views import LogoutView
from django.contrib.sessions.models import Session
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from apps.accounts.forms import (
    AuthPasswordForm,
    AuthPhoneForm,
    PasswordResetConfirmForm,
    PasswordResetRequestForm,
    PasswordResetVerifyForm,
    RegisterForm,
)
from apps.accounts.models import User
from apps.accounts import otp as otp_mod
from apps.accounts.sms import get_sms_backend
from apps.accounts.throttling import (
    LOGIN_MAX_ATTEMPTS,
    LOGIN_WINDOW_SECONDS,
    REGISTER_MAX_ATTEMPTS,
    REGISTER_WINDOW_SECONDS,
    bump,
    clear_keys,
    is_throttled,
    login_keys,
    register_key,
)
from apps.shops.models import Shop

logger = logging.getLogger(__name__)
RESET_SESSION_KEY = "password_reset_user_id"
RESET_SESSION_PHONE = "password_reset_phone"
AUTH_PHONE_KEY = "auth_gateway_phone"
AUTH_MODE_KEY = "auth_gateway_mode"
GENERIC_RESET_MSG = "اگر این شماره ثبت شده باشد، کد بازیابی برایتان پیامک می‌شود."
THROTTLE_MSG = "تعداد تلاش‌های ناموفق زیاد بوده است. چند دقیقه دیگر دوباره امتحان کنید."


def _safe_next_url(request):
    candidate = (request.POST.get("next") or request.GET.get("next") or "").strip()
    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return settings.LOGIN_REDIRECT_URL


def _clear_auth_gateway(request):
    request.session.pop(AUTH_PHONE_KEY, None)
    request.session.pop(AUTH_MODE_KEY, None)


def _auth_context(step, form, phone="", next_url=""):
    titles = {
        "phone": "ورود | ثبت‌نام | BENQ",
        "password": "ورود | BENQ",
        "register": "ثبت‌نام | BENQ",
    }
    return {
        "step": step,
        "form": form,
        "phone": phone,
        "next_url": next_url,
        "seo_title": titles.get(step, "ورود | ثبت‌نام | BENQ"),
        "seo_robots": "noindex, nofollow",
    }


@require_http_methods(["GET", "POST"])
def auth_gateway(request):
    if request.user.is_authenticated:
        return redirect(_safe_next_url(request))

    next_url = (request.POST.get("next") or request.GET.get("next") or "").strip()

    if request.method == "GET" and request.GET.get("reset") == "1":
        _clear_auth_gateway(request)
        target = reverse("accounts:login")
        if next_url:
            target = f"{target}?next={next_url}"
        return redirect(target)

    phone = request.session.get(AUTH_PHONE_KEY) or ""
    mode = request.session.get(AUTH_MODE_KEY) or ""

    if request.method == "POST":
        action = (request.POST.get("action") or "continue").strip()
        if action == "reset":
            _clear_auth_gateway(request)
            target = reverse("accounts:login")
            if next_url:
                target = f"{target}?next={next_url}"
            return redirect(target)

        if not phone or not mode:
            form = AuthPhoneForm(request.POST)
            keys = login_keys(request, (request.POST.get("phone") or "").strip())
            if is_throttled(*keys, limit=LOGIN_MAX_ATTEMPTS):
                messages.error(request, THROTTLE_MSG)
                return render(
                    request,
                    "accounts/auth.html",
                    _auth_context("phone", AuthPhoneForm(), next_url=next_url),
                )
            bump(*keys, timeout=LOGIN_WINDOW_SECONDS)
            if form.is_valid():
                phone = form.cleaned_data["phone"]
                user = User.objects.filter(phone=phone).first()
                if user and not user.is_active:
                    messages.error(request, "این حساب غیرفعال است.")
                    return render(
                        request,
                        "accounts/auth.html",
                        _auth_context("phone", AuthPhoneForm(), next_url=next_url),
                    )
                request.session[AUTH_PHONE_KEY] = phone
                request.session[AUTH_MODE_KEY] = "password" if user else "register"
                target = reverse("accounts:login")
                if next_url:
                    target = f"{target}?next={next_url}"
                return redirect(target)
            return render(
                request,
                "accounts/auth.html",
                _auth_context("phone", form, next_url=next_url),
            )

        if mode == "password":
            form = AuthPasswordForm(request.POST)
            keys = login_keys(request, phone)
            if is_throttled(*keys, limit=LOGIN_MAX_ATTEMPTS):
                messages.error(request, THROTTLE_MSG)
                return render(
                    request,
                    "accounts/auth.html",
                    _auth_context("password", AuthPasswordForm(), phone=phone, next_url=next_url),
                )
            if form.is_valid():
                user = authenticate(request, username=phone, password=form.cleaned_data["password"])
                if user is not None:
                    clear_keys(*keys)
                    _clear_auth_gateway(request)
                    login(request, user)
                    messages.success(request, "خوش آمدید.")
                    return redirect(_safe_next_url(request))
                bump(*keys, timeout=LOGIN_WINDOW_SECONDS)
                form.add_error("password", "رمز عبور نادرست است.")
            return render(
                request,
                "accounts/auth.html",
                _auth_context("password", form, phone=phone, next_url=next_url),
            )

        if mode == "register":
            form = RegisterForm(request.POST, locked_phone=phone)
            key = register_key(request)
            if is_throttled(key, limit=REGISTER_MAX_ATTEMPTS):
                messages.error(request, "ثبت‌نام از این آدرس موقتاً محدود شده است. بعداً دوباره تلاش کنید.")
                return render(
                    request,
                    "accounts/auth.html",
                    _auth_context("register", form, phone=phone, next_url=next_url),
                )
            bump(key, timeout=REGISTER_WINDOW_SECONDS)
            if form.is_valid():
                user = form.save()
                if user.role == User.Role.SHOP:
                    Shop.objects.create(
                        owner=user,
                        name=form.cleaned_data["shop_name"],
                        city=user.city,
                        phone=user.phone,
                        status=Shop.Status.PENDING,
                    )
                _clear_auth_gateway(request)
                login(request, user)
                if user.role == User.Role.SHOP:
                    messages.success(
                        request,
                        "حساب فروشگاه ساخته شد. صفحه فروشگاه پس از تأیید مدیریت منتشر می‌شود.",
                    )
                else:
                    messages.success(request, "ثبت‌نام انجام شد.")
                return redirect("accounts:profile")
            return render(
                request,
                "accounts/auth.html",
                _auth_context("register", form, phone=phone, next_url=next_url),
            )

    if phone and mode == "password":
        return render(
            request,
            "accounts/auth.html",
            _auth_context("password", AuthPasswordForm(), phone=phone, next_url=next_url),
        )
    if phone and mode == "register":
        return render(
            request,
            "accounts/auth.html",
            _auth_context(
                "register",
                RegisterForm(locked_phone=phone),
                phone=phone,
                next_url=next_url,
            ),
        )

    return render(
        request,
        "accounts/auth.html",
        _auth_context("phone", AuthPhoneForm(), next_url=next_url),
    )


class SignOutView(LogoutView):
    next_page = "core:home"
    http_method_names = ["post", "options"]


def register(request):
    """Legacy URL: send guests into the unified auth gateway."""
    if request.user.is_authenticated:
        return redirect("core:home")
    target = reverse("accounts:login")
    next_url = (request.GET.get("next") or "").strip()
    if next_url:
        target = f"{target}?next={next_url}"
    return redirect(target)


@login_required
def profile(request):
    return render(
        request,
        "accounts/profile.html",
        {
            "shop": request.user.owned_shop(),
            "listing_count": request.user.listings.count(),
        },
    )


@login_required
def password_change(request):
    form = PasswordChangeForm(request.user, request.POST or None)
    form.fields["old_password"].label = "رمز فعلی"
    form.fields["new_password1"].label = "رمز جدید"
    form.fields["new_password2"].label = "تکرار رمز جدید"
    for field in form.fields.values():
        field.widget.attrs.setdefault("class", "control")
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        messages.success(request, "رمز عبور به‌روز شد.")
        return redirect("accounts:profile")
    return render(
        request,
        "accounts/password_change.html",
        {
            "form": form,
            "seo_title": "تغییر رمز عبور | BENQ",
            "seo_robots": "noindex, nofollow",
        },
    )


@login_required
@require_POST
def become_seller(request):
    if request.user.role == User.Role.BUYER:
        request.user.role = User.Role.PERSONAL
        request.user.save(update_fields=["role"])
        messages.success(request, "حساب شما به فروشنده شخصی تغییر کرد.")
    return redirect("catalog:create")


def _client_ip(request):
    return (request.META.get("REMOTE_ADDR") or "").strip()


@require_http_methods(["GET", "POST"])
def password_reset_request(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    form = PasswordResetRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        phone = form.cleaned_data["phone"]
        ip = _client_ip(request)
        if otp_mod.request_throttled(phone, ip):
            messages.error(request, "درخواست‌های بازیابی موقتاً محدود شده است. بعداً تلاش کنید.")
            return render(request, "accounts/password_reset_request.html", {"form": form})
        otp_mod.bump_request_counters(phone, ip)
        user = User.objects.filter(phone=phone, is_active=True).first()
        if user:
            code = otp_mod.generate_code()
            otp_mod.store_otp(phone, code)
            try:
                get_sms_backend().send(
                    phone,
                    f"کد بازیابی BENQ: {code}\nاین کد تا ۵ دقیقه معتبر است.",
                )
            except Exception:
                otp_mod.clear_otp(phone)
                # Do not reveal delivery failure details or OTP; keep enumeration-safe UX.
                logger.warning("password_reset_sms_failed phone_suffix=%s", phone[-4:])
        messages.success(request, GENERIC_RESET_MSG)
        return redirect("accounts:password_reset_verify")
    return render(
        request,
        "accounts/password_reset_request.html",
        {"form": form, "seo_title": "بازیابی رمز عبور | BENQ", "seo_robots": "noindex, nofollow"},
    )


@require_http_methods(["GET", "POST"])
def password_reset_verify(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    form = PasswordResetVerifyForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        phone = form.cleaned_data["phone"]
        code = form.cleaned_data["code"]
        user = User.objects.filter(phone=phone, is_active=True).first()
        if user and otp_mod.verify_otp(phone, code):
            request.session[RESET_SESSION_KEY] = user.pk
            request.session[RESET_SESSION_PHONE] = phone
            request.session.set_expiry(600)
            messages.success(request, "کد تأیید شد. رمز جدید را وارد کنید.")
            return redirect("accounts:password_reset_confirm")
        messages.error(request, "کد نامعتبر است یا منقضی شده است.")
    return render(
        request,
        "accounts/password_reset_verify.html",
        {"form": form, "seo_title": "تأیید کد بازیابی | BENQ", "seo_robots": "noindex, nofollow"},
    )


@require_http_methods(["GET", "POST"])
def password_reset_confirm(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")
    user_id = request.session.get(RESET_SESSION_KEY)
    phone = request.session.get(RESET_SESSION_PHONE)
    user = User.objects.filter(pk=user_id, phone=phone, is_active=True).first() if user_id and phone else None
    if user is None:
        messages.error(request, "جلسه بازیابی معتبر نیست. دوباره درخواست دهید.")
        return redirect("accounts:password_reset")
    form = PasswordResetConfirmForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user.set_password(form.cleaned_data["password1"])
        user.save(update_fields=["password"])
        # Invalidate other sessions for this user.
        _flush_user_sessions(user.pk)
        for key in (RESET_SESSION_KEY, RESET_SESSION_PHONE):
            request.session.pop(key, None)
        messages.success(request, "رمز عبور به‌روز شد. اکنون وارد شوید.")
        return redirect("accounts:login")
    return render(
        request,
        "accounts/password_reset_confirm.html",
        {"form": form, "seo_title": "رمز جدید | BENQ", "seo_robots": "noindex, nofollow"},
    )


def _flush_user_sessions(user_id: int) -> None:
    """Drop Django DB sessions belonging to the user (best-effort)."""
    try:
        for session in Session.objects.filter(expire_date__gte=timezone.now()).iterator():
            data = session.get_decoded()
            if str(data.get("_auth_user_id")) == str(user_id):
                session.delete()
    except Exception:
        logger.exception("session_flush_failed")
