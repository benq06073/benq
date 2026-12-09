"""Replace generated accessory cards with real Digikala CDN images."""
from __future__ import annotations

import os
import re
import sys
import urllib.request
from pathlib import Path

import django
from django.core.files.base import ContentFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")
django.setup()

from apps.catalog.models import Listing, ListingImage  # noqa: E402

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    )
}

IMAGES = {
    "22564205": [
        "https://dkstatics-public.digikala.com/digikala-products/8e519d93925931603648fa61a96f3fa0a9c31c42_1787322246.jpg",
        "https://dkstatics-public.digikala.com/digikala-products/a886813e301a666bda7a855bb83d053c47a3498b_1787322246.jpg",
    ],
    "7122435": [
        "https://dkstatics-public.digikala.com/digikala-products/b29bc5052c45a0c13db0b7dbb7f5fe32e4237efb_1637735358.jpg",
        "https://dkstatics-public.digikala.com/digikala-products/ce641304a0fded88eab03672c8f03520157bdc96_1637414024.jpg",
    ],
    "23197203": [
        "https://dkstatics-public.digikala.com/digikala-products/3b233fa3b71dd629b1416f778b932de5fffdac0c_1794218378.jpg",
        "https://dkstatics-public.digikala.com/digikala-products/8698e894887f0e41a0398e136e96f8af1ede56c6_1794218386.jpg",
    ],
    "22371165": [
        "https://dkstatics-public.digikala.com/digikala-products/417e7d8b02803a361d6c6c5fd31f45b57210a358_1785229795.jpg",
        "https://dkstatics-public.digikala.com/digikala-products/1300bedb29f5cb44f04886ee86955e97ce5c3a2a_1785229801.jpg",
    ],
    "23116152": [
        "https://dkstatics-public.digikala.com/digikala-products/5b61361d9c80657552f79159168930c59662217a_1793606228.jpg",
        "https://dkstatics-public.digikala.com/digikala-products/a1cd09436a271969ef6daf233c1caf7636f32296_1793534041.jpg",
    ],
    "22390740": [
        "https://dkstatics-public.digikala.com/digikala-products/7b8d9d1ad8504a0ecb867fb0f8a0b02b47e97f60_1785425536.jpg",
        "https://dkstatics-public.digikala.com/digikala-products/7ff6231b91625a33e9a372447e6bce5857385d65_1785425536.jpg",
    ],
    "22803192": [
        "https://dkstatics-public.digikala.com/digikala-products/c85fd3b0ae1f1330a632797647341c2b5d303289_1790444735.jpg",
        "https://dkstatics-public.digikala.com/digikala-products/ebd48046fac8f40fe178426643494ad8b70ecb2e_1790098146.jpg",
    ],
    "20707250": [
        "https://dkstatics-public.digikala.com/digikala-products/945307b47b8df4a04b86047cae70386b8fa9ef09_1760780741.jpg",
        "https://dkstatics-public.digikala.com/digikala-products/ea45781c5c99ed40f27d8628dd96903c493460fa_1760780741.jpg",
    ],
    "18895360": [
        "https://dkstatics-public.digikala.com/digikala-products/af12a73c118905d4e21aff88f7328fbddd78e204_1744875794.jpg",
        "https://dkstatics-public.digikala.com/digikala-products/36b66f885ccfc7058d0cef3ba1ec553f2f9944f6_1744440672.jpg",
    ],
    "18145865": [
        "https://dkstatics-public.digikala.com/digikala-products/245c0e5c78bb97fc232eba80c69edca80ba23ffc_1737999422.jpg",
        "https://dkstatics-public.digikala.com/digikala-products/e02b0834a8d62615e29bf3acb71992dc4b3b3b2b_1737999423.jpg",
    ],
}


def download(url: str) -> bytes:
    clean = re.sub(r"\?.*$", "", url)
    request = urllib.request.Request(clean, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=40) as response:
        payload = response.read()
    if len(payload) < 3000:
        raise RuntimeError(f"image too small for {clean}")
    return payload


def main() -> None:
    for dkp, urls in IMAGES.items():
        listing = Listing.objects.filter(description__contains=f"dkp-{dkp}").first()
        if listing is None:
            print(f"missing listing for {dkp}")
            continue
        listing.images.all().delete()
        order = 1
        for url in urls:
            try:
                payload = download(url)
            except Exception as exc:  # noqa: BLE001
                print(f"fail {dkp} {url}: {exc}")
                continue
            image = ListingImage(listing=listing, sort_order=order)
            image.image.save(f"{listing.slug}-{order}.jpg", ContentFile(payload), save=True)
            order += 1
        print(f"updated {listing.slug} images={listing.images.count()}")


if __name__ == "__main__":
    main()
