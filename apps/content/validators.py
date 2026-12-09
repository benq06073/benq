from urllib.parse import urlparse

from django.core.exceptions import ValidationError


def validate_banner_link(value):
    """Allow only internal paths ("/phones/") or https URLs; blocks javascript:, data: and protocol-relative links."""
    value = (value or "").strip()
    if any(char.isspace() or ord(char) < 32 for char in value):
        raise ValidationError("نشانی نباید فاصله یا نویسه کنترلی داشته باشد.")
    if value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return
    parsed = urlparse(value)
    if parsed.scheme == "https" and parsed.netloc:
        return
    raise ValidationError("نشانی باید یک مسیر داخلی (مثل /phones/) یا آدرسی با https:// باشد.")
