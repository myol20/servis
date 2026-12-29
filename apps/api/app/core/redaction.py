"""Masking helpers for personal data that must not appear in logs."""

import re
from collections.abc import Mapping
from typing import Any

MASK = "[REDACTED]"

_SENSITIVE_KEYS = frozenset(
    {
        "vin",
        "vin_number",
        "chassis_number",
        "sasi",
        "sasi_no",
        "plate",
        "plate_number",
        "license_plate",
        "plaka",
        "phone",
        "phone_number",
        "telephone",
        "telefon",
        "gsm",
        "mobile",
        "lat",
        "lon",
        "lng",
        "latitude",
        "longitude",
        "enlem",
        "boylam",
        "coord",
        "coords",
        "coordinate",
        "coordinates",
        "koordinat",
        "koordinatlar",
        "location",
        "konum",
        "password",
        "parola",
        "token",
        "access_token",
        "refresh_token",
        "authorization",
        "cookie",
        "secret",
        "api_key",
        "email",
        "e_posta",
        "eposta",
        "password_hash",
        "token_hash",
        "set_cookie",
        "session",
        "vin_encrypted",
        "plate_encrypted",
        "vin_masked",
        "plate_masked",
        "vehicle_data_encryption_key",
        "encryption_key",
        "description",
        "signature",
        "attachment_signing_key",
        "signing_key",
        "ml_export_salt",
        "salt",
        "mfa_code",
        "otp",
        "totp",
        "otpauth_uri",
        "recovery_code",
        "recovery_codes",
        "recovery_code_hashes",
        "secret_encrypted",
    }
)

_SENSITIVE_SUFFIXES = (
    "_vin",
    "_plate",
    "_plaka",
    "_phone",
    "_telefon",
    "_lat",
    "_lon",
    "_lng",
    "_latitude",
    "_longitude",
    "_coordinates",
    "_password",
    "_token",
    "_secret",
    "_api_key",
    "_email",
    "_password_hash",
    "_token_hash",
    "_cookie",
    "_encryption_key",
    "_signing_key",
)

_CAMEL_CASE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")

_KEY_VALUE = re.compile(
    r"(?i)(?P<key>\b(?:vin|plate|license_plate|plaka|phone|phone_number|telefon|gsm|"
    r"lat|lon|lng|latitude|longitude|enlem|boylam|password|password_hash|new_password|"
    r"token|token_hash|reset_token|session_token|oto_session|cookie|api_key|signature|"
    r"secret|mfa_code|otp|totp|recovery_code)\b"
    r"[\"']?\s*[:=]\s*)"
    r"(?P<value>\"[^\"]*\"|'[^']*'"
    r"|\d{2}[ -]?[A-Za-z]{1,3}[ -]?\d{2,5}\b"
    r"|\+?[\d(][\d() -]{8,}\d"
    r"|[^\s,&;}\]\"']+)"
)

_VIN = re.compile(
    r"(?i)\b(?=[A-HJ-NPR-Z0-9]*[A-HJ-NPR-Z])(?=[A-HJ-NPR-Z0-9]*\d)[A-HJ-NPR-Z0-9]{17}\b"
)

_PHONE = re.compile(
    r"(?<![\w.])(?:\+?90[\s.-]?|0)?\(?5\d{2}\)?[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}(?![\w.])"
    r"|(?<![\w.])(?:\+90[\s.-]?|0)\(?[2-4]\d{2}\)?[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}(?![\w.])"
)

_PLATE = re.compile(
    r"(?<![\w.-])(?:0[1-9]|[1-7]\d|8[01])[\s-]?"
    r"(?:[A-Z][\s-]?\d{4,5}|[A-Z]{2}[\s-]?\d{3,4}|[A-Z]{3}[\s-]?\d{2,3})"
    r"(?![\w-])"
)

_COORD_PAIR = re.compile(r"(?<![\w.])-?\d{1,3}\.\d{3,}\s*[,;/]\s*-?\d{1,3}\.\d{3,}(?![\w.])")

_WKT_POINT = re.compile(r"(?i)\bPOINT\s*Z?\s*\([^)]*\)")

_EMAIL = re.compile(r"[\w.%+-]+@[\w-]+(?:\.[\w-]+)+")

_ARGON2 = re.compile(r"\$argon2(?:id|i|d)\$[^\s'\"]+")

_BEARER = re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]{8,}")

_OTPAUTH = re.compile(r"(?i)otpauth://\S+")


def _normalize_key(key: str) -> str:
    return _CAMEL_CASE.sub("_", key).lower().replace("-", "_").replace(" ", "_")


def is_sensitive_key(key: str) -> bool:
    normalized = _normalize_key(key)
    return normalized in _SENSITIVE_KEYS or normalized.endswith(_SENSITIVE_SUFFIXES)


def redact_text(text: str) -> str:
    text = _OTPAUTH.sub(MASK, text)
    text = _BEARER.sub(rf"\1 {MASK}", text)
    text = _KEY_VALUE.sub(lambda m: f"{m.group('key')}{MASK}", text)
    text = _ARGON2.sub(MASK, text)
    text = _EMAIL.sub(MASK, text)
    text = _WKT_POINT.sub(MASK, text)
    text = _COORD_PAIR.sub(MASK, text)
    text = _VIN.sub(MASK, text)
    text = _PHONE.sub(MASK, text)
    return _PLATE.sub(MASK, text)


def redact(value: Any) -> Any:
    """Return a copy of ``value`` with sensitive fields and patterns masked."""
    if isinstance(value, Mapping):
        return {
            key: MASK if isinstance(key, str) and is_sensitive_key(key) else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list | tuple | set | frozenset):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return redact_text(value)
    if value is None or isinstance(value, bool | int | float):
        return value
    return redact_text(str(value))
