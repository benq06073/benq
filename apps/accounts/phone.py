import re

from django.core.exceptions import ValidationError

PHONE_RE = re.compile(r"^09\d{9}$")


def normalize_phone(value):
    digits = "".join(character for character in str(value) if character.isdigit())
    if digits.startswith("0098") and len(digits) == 14:
        digits = "0" + digits[4:]
    elif digits.startswith("98") and len(digits) == 12:
        digits = "0" + digits[2:]
    elif digits.startswith("9") and len(digits) == 10:
        digits = "0" + digits
    if not PHONE_RE.fullmatch(digits):
        raise ValidationError("شماره موبایل را با ۱۱ رقم و با ۰۹ وارد کنید.")
    return digits
