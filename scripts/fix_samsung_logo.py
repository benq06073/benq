"""Make Samsung wordmark fill its frame like other brand icons."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import django
from django.core.files.base import ContentFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")
django.setup()

from apps.catalog.models import Brand  # noqa: E402

src = (ROOT / "media" / "brands" / "samsung.svg").read_text(encoding="utf-8")
match = re.search(r'<path[^>]*d="([^"]+)"', src)
if not match:
    raise SystemExit("Samsung path not found")

svg = (
    '<svg role="img" viewBox="0 0 24 9" xmlns="http://www.w3.org/2000/svg">'
    f'<path fill="#1428A0" transform="translate(0 -7.5)" d="{match.group(1)}"/>'
    "</svg>\n"
)

(ROOT / "static" / "img" / "brands" / "samsung.svg").write_text(svg, encoding="utf-8")
brand = Brand.objects.get(slug="samsung")
if brand.logo:
    brand.logo.delete(save=False)
brand.logo.save("samsung.svg", ContentFile(svg.encode("utf-8")), save=True)
print("updated", brand.logo.url)
