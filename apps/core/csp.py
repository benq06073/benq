"""Content-Security-Policy middleware (report-only by default)."""

from __future__ import annotations

import secrets

from django.conf import settings


def build_csp(nonce: str) -> str:
    connect = ["'self'", "ws:", "wss:"]
    # Allow absolute SITE_URL origin for websocket/API when set.
    site = (getattr(settings, "SITE_URL", "") or "").rstrip("/")
    if site.startswith("https://") or site.startswith("http://"):
        connect.append(site)
        if site.startswith("https://"):
            connect.append("wss://" + site[len("https://") :])
        elif site.startswith("http://"):
            connect.append("ws://" + site[len("http://") :])

    img_src = ["'self'", "data:", "blob:"]
    for origin in getattr(settings, "CSP_IMG_SRC_EXTRA", []) or []:
        origin = (origin or "").strip()
        if origin and origin not in img_src:
            img_src.append(origin)

    directives = {
        "default-src": ["'self'"],
        "base-uri": ["'self'"],
        "object-src": ["'none'"],
        "frame-ancestors": ["'none'"],
        "form-action": ["'self'"],
        "script-src": ["'self'", f"'nonce-{nonce}'"],
        # Many templates use style="--var: …" for charts/cards; keep inline styles until migrated.
        "style-src": ["'self'", "'unsafe-inline'"],
        "img-src": img_src,
        "font-src": ["'self'"],
        "connect-src": connect,
        "frame-src": ["'none'"],
        "worker-src": ["'self'", "blob:"],
    }
    if getattr(settings, "CSP_UPGRADE_INSECURE_REQUESTS", False):
        directives["upgrade-insecure-requests"] = []

    parts = []
    for name, values in directives.items():
        if values:
            parts.append(f"{name} {' '.join(values)}")
        else:
            parts.append(name)
    return "; ".join(parts)


class ContentSecurityPolicyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        nonce = secrets.token_urlsafe(16)
        request.csp_nonce = nonce
        response = self.get_response(request)
        if not getattr(settings, "CSP_ENABLED", True):
            return response
        header = (
            "Content-Security-Policy"
            if getattr(settings, "CSP_ENFORCE", False)
            else "Content-Security-Policy-Report-Only"
        )
        response[header] = build_csp(nonce)
        return response
