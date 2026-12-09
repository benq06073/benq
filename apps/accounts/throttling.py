"""Lightweight cache-backed throttles for auth abuse (no extra dependency)."""

from __future__ import annotations

from django.core.cache import cache

LOGIN_WINDOW_SECONDS = 15 * 60
LOGIN_MAX_ATTEMPTS = 8
REGISTER_WINDOW_SECONDS = 60 * 60
REGISTER_MAX_ATTEMPTS = 10


def _client_ip(request) -> str:
    # Trust only REMOTE_ADDR; reverse proxies should rewrite it, not append XFF blindly.
    return (request.META.get("REMOTE_ADDR") or "unknown").strip()


def login_keys(request, phone: str) -> tuple[str, str]:
    return f"auth:login:ip:{_client_ip(request)}", f"auth:login:phone:{phone or '-'}"


def register_key(request) -> str:
    return f"auth:register:ip:{_client_ip(request)}"


def is_throttled(*keys: str, limit: int) -> bool:
    return any((cache.get(key) or 0) >= limit for key in keys)


def bump(*keys: str, timeout: int) -> None:
    for key in keys:
        if cache.add(key, 1, timeout=timeout):
            continue
        try:
            cache.incr(key)
        except ValueError:
            cache.set(key, 1, timeout=timeout)


def clear_keys(*keys: str) -> None:
    cache.delete_many(list(keys))
