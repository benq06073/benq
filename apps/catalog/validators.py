import io
import os
import re

from django.core.exceptions import ValidationError
from PIL import Image, ImageFile, UnidentifiedImageError

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
# Raster only — SVG uploads are rejected to avoid stored scriptable content in /media/.
BRAND_LOGO_EXTENSIONS = ALLOWED_EXTENSIONS
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_BRAND_LOGO_BYTES = 2 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000

Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
ImageFile.LOAD_TRUNCATED_IMAGES = False

_SVG_DANGEROUS = re.compile(
    rb"<(?:script|foreignobject|iframe|embed|object|image)|on[a-z]+\s*=|javascript:|data:text/html",
    re.I,
)


def _validate_raster_image(uploaded, *, max_bytes=MAX_IMAGE_BYTES):
    extension = os.path.splitext(uploaded.name)[1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ValidationError("فقط تصویر JPG، PNG یا WEBP مجاز است.")
    if uploaded.size > max_bytes:
        raise ValidationError("حجم فایل بیش از حد مجاز است.")

    uploaded.seek(0)
    payload = uploaded.read()
    uploaded.seek(0)
    try:
        with Image.open(io.BytesIO(payload)) as image:
            image.verify()
        uploaded.seek(0)
        with Image.open(io.BytesIO(payload)) as image:
            width, height = image.size
            if width * height > MAX_IMAGE_PIXELS:
                raise ValidationError("ابعاد تصویر بیش از حد مجاز است.")
            image.load()
            image_format = image.format
            width, height = image.size
    except Image.DecompressionBombError as exc:
        raise ValidationError("ابعاد تصویر بیش از حد مجاز است.") from exc
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError("فایل تصویر معتبر نیست.") from exc

    if image_format not in ALLOWED_FORMATS:
        raise ValidationError("فرمت تصویر مجاز نیست.")
    if width > 8000 or height > 8000:
        raise ValidationError("ابعاد تصویر بیش از حد مجاز است.")


def validate_listing_image(uploaded):
    _validate_raster_image(uploaded, max_bytes=MAX_IMAGE_BYTES)


def validate_brand_logo(uploaded):
    extension = os.path.splitext(uploaded.name)[1].lower()
    if extension == ".svg":
        raise ValidationError("آپلود SVG برای لوگو مجاز نیست؛ از JPG، PNG یا WEBP استفاده کنید.")
    if extension not in BRAND_LOGO_EXTENSIONS:
        raise ValidationError("لوگو باید JPG، PNG یا WEBP باشد.")
    if uploaded.size > MAX_BRAND_LOGO_BYTES:
        raise ValidationError("حجم لوگو باید کمتر از ۲ مگابایت باشد.")
    # Defense in depth if an SVG slips past extension checks via spoofed content.
    uploaded.seek(0)
    head = uploaded.read(4096)
    uploaded.seek(0)
    if b"<svg" in head.lower() or _SVG_DANGEROUS.search(head):
        raise ValidationError("محتوای فایل برای لوگو مجاز نیست.")
    _validate_raster_image(uploaded, max_bytes=MAX_BRAND_LOGO_BYTES)
