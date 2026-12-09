"""Download official brand logos and assign them to Brand.logo."""
from __future__ import annotations

import os
import re
import ssl
import sys
import urllib.request
from pathlib import Path

import django
from django.core.files.base import ContentFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")
django.setup()

from apps.catalog.models import Brand  # noqa: E402

CTX = ssl.create_default_context()
UA = {"User-Agent": "BENQLogoBot/1.0 (local development project)"}
STATIC = ROOT / "static" / "img" / "brands"

SOURCES = {
    "apple": (
        "https://raw.githubusercontent.com/simple-icons/simple-icons/develop/icons/apple.svg",
        "#000000",
    ),
    "samsung": (
        "https://raw.githubusercontent.com/simple-icons/simple-icons/develop/icons/samsung.svg",
        "#1428A0",
    ),
    "xiaomi": (
        "https://raw.githubusercontent.com/simple-icons/simple-icons/develop/icons/xiaomi.svg",
        "#FF6900",
    ),
    "huawei": (
        "https://raw.githubusercontent.com/simple-icons/simple-icons/develop/icons/huawei.svg",
        "#CF0A2C",
    ),
    "nothing": (
        "https://upload.wikimedia.org/wikipedia/commons/3/30/Nothing.svg",
        None,
    ),
}

GOOGLE_SVG = """<svg role="img" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><title>Google</title><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/><path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/><path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/></svg>
"""


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(request, timeout=30, context=CTX) as response:
        return response.read()


def colorize(svg: bytes, color: str | None) -> bytes:
    text = svg.decode("utf-8")
    text = re.sub(r"<title>.*?</title>", "", text, flags=re.I | re.S)
    if color:
        if 'fill="' in text:
            text = re.sub(r'fill="[^"]*"', f'fill="{color}"', text)
        else:
            text = text.replace("<path ", f'<path fill="{color}" ', 1)
    return text.encode("utf-8")


def main() -> None:
    STATIC.mkdir(parents=True, exist_ok=True)
    payloads: dict[str, bytes] = {"google": GOOGLE_SVG.encode("utf-8")}
    for slug, (url, color) in SOURCES.items():
        payloads[slug] = colorize(fetch(url), color)
        print(f"fetched {slug} ({len(payloads[slug])} bytes)")

    for slug, data in payloads.items():
        (STATIC / f"{slug}.svg").write_bytes(data)
        brand = Brand.objects.filter(slug=slug).first()
        if brand is None:
            print("missing brand", slug)
            continue
        if brand.logo:
            brand.logo.delete(save=False)
        brand.logo.save(f"{slug}.svg", ContentFile(data), save=True)
        print(f"assigned {slug} -> {brand.logo.url}")


if __name__ == "__main__":
    main()
