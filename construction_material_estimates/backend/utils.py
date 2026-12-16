"""Shared helpers: paths, input validation, password hashing, formatting."""
import hashlib
import hmac
import math
import re
import secrets
from datetime import datetime
from pathlib import Path

from backend.errors import ValidationError

ROOT = Path(__file__).resolve().parent.parent
SPLASH_DIR = ROOT / "splash"
IMAGES_DIR = SPLASH_DIR / "images"
DATA_DIR = SPLASH_DIR / "data"


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def slugify(text) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_") or "item"


def require_text(value, field: str, max_len: int = 80) -> str:
    text = str(value if value is not None else "").strip()
    if not text:
        raise ValidationError(f"{field} is required.")
    if len(text) > max_len:
        raise ValidationError(f"{field} is too long (max {max_len} characters).")
    return text


def parse_float(value, field: str, minimum=None, maximum=None) -> float:
    try:
        number = float(str(value).strip().replace(",", ""))
    except (TypeError, ValueError):
        raise ValidationError(f"{field} must be a number.") from None
    if math.isnan(number) or math.isinf(number):
        raise ValidationError(f"{field} must be a real number.")
    if minimum is not None and number < minimum:
        raise ValidationError(f"{field} must be at least {minimum:g}.")
    if maximum is not None and number > maximum:
        raise ValidationError(f"{field} must be at most {maximum:g}.")
    return number


def validate_phone(value, required: bool = True) -> str:
    text = str(value or "").strip()
    if not text:
        if required:
            raise ValidationError("Phone number is required (so the buyer can contact the supplier).")
        return ""
    digits = re.sub(r"\D", "", text)
    if not re.fullmatch(r"\+?[\d\s\-()]+", text) or not 7 <= len(digits) <= 15:
        raise ValidationError("Phone number is not valid (7-15 digits, e.g. 0300-1234567).")
    return text


def validate_username(value) -> str:
    name = str(value or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9_]{3,20}", name):
        raise ValidationError("Username must be 3-20 letters, digits or underscore.")
    return name


def validate_password(value) -> str:
    if len(str(value or "")) < 6:
        raise ValidationError("Password must be at least 6 characters.")
    return value


def hash_password(password: str, salt: str = None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 120_000).hex()
    return salt, digest


def verify_password(password: str, salt: str, digest: str) -> bool:
    return hmac.compare_digest(hash_password(password, salt)[1], digest)


def money(amount: float) -> str:
    return f"Rs {amount + 0.0:,.2f}"  # "+ 0.0" turns -0.0 into 0.0


def qty_text(quantity: float) -> str:
    return f"{quantity:,.0f}" if float(quantity).is_integer() else f"{quantity:,.2f}"
