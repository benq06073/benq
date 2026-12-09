"""Secure phone OTP helpers for password recovery (HMAC-at-rest, never log codes)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass

from django.conf import settings
from django.core.cache import cache

OTP_LENGTH = 6
OTP_TTL_SECONDS = 5 * 60
OTP_MAX_VERIFY_ATTEMPTS = 5
OTP_REQUEST_LIMIT = 5
OTP_REQUEST_WINDOW = 60 * 60
OTP_IP_LIMIT = 20
OTP_IP_WINDOW = 60 * 60


@dataclass(frozen=True)
class OtpIssueResult:
    issued: bool
    delivery_ok: bool


def _pepper() -> bytes:
    return (settings.SECRET_KEY + ":benq-otp").encode("utf-8")


def _digest(phone: str, code: str) -> str:
    material = f"{phone}:{code}".encode("utf-8")
    return hmac.new(_pepper(), material, hashlib.sha256).hexdigest()


def _phone_bucket(phone: str) -> str:
    return hashlib.sha256(f"{settings.SECRET_KEY}:phone:{phone}".encode()).hexdigest()[:32]


def request_keys(phone: str, ip: str) -> tuple[str, str]:
    return f"otp:req:phone:{_phone_bucket(phone)}", f"otp:req:ip:{ip or 'unknown'}"


def _otp_key(phone: str) -> str:
    return f"otp:code:{_phone_bucket(phone)}"


def generate_code() -> str:
    return f"{secrets.randbelow(10**OTP_LENGTH):0{OTP_LENGTH}d}"


def store_otp(phone: str, code: str) -> None:
    cache.set(
        _otp_key(phone),
        {"digest": _digest(phone, code), "attempts": 0},
        timeout=OTP_TTL_SECONDS,
    )


def clear_otp(phone: str) -> None:
    cache.delete(_otp_key(phone))


def verify_otp(phone: str, code: str) -> bool:
    payload = cache.get(_otp_key(phone))
    if not payload or not isinstance(payload, dict):
        return False
    attempts = int(payload.get("attempts") or 0)
    if attempts >= OTP_MAX_VERIFY_ATTEMPTS:
        clear_otp(phone)
        return False
    expected = payload.get("digest") or ""
    ok = hmac.compare_digest(expected, _digest(phone, (code or "").strip()))
    if ok:
        clear_otp(phone)
        return True
    payload["attempts"] = attempts + 1
    cache.set(_otp_key(phone), payload, timeout=OTP_TTL_SECONDS)
    if payload["attempts"] >= OTP_MAX_VERIFY_ATTEMPTS:
        clear_otp(phone)
    return False


def bump_request_counters(phone: str, ip: str) -> None:
    phone_key, ip_key = request_keys(phone, ip)
    for key, timeout in ((phone_key, OTP_REQUEST_WINDOW), (ip_key, OTP_IP_WINDOW)):
        if cache.add(key, 1, timeout=timeout):
            continue
        try:
            cache.incr(key)
        except ValueError:
            cache.set(key, 1, timeout=timeout)


def request_throttled(phone: str, ip: str) -> bool:
    phone_key, ip_key = request_keys(phone, ip)
    return (cache.get(phone_key) or 0) >= OTP_REQUEST_LIMIT or (cache.get(ip_key) or 0) >= OTP_IP_LIMIT
