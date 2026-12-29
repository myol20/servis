"""Pseudonymization and personal-data scanning for ML exports."""

import hashlib
import hmac
import re
import unicodedata
import uuid
from collections.abc import Iterable, Mapping
from typing import Any

from app.core.redaction import is_sensitive_key, redact_text

MIN_SALT_LENGTH = 32
# Hex digits mapped to letters so pseudonyms never look like numbers, plates or VINs.
_LETTERS = str.maketrans("0123456789abcdef", "abcdefghijklmnop")

FORBIDDEN_KEYS = frozenset(
    {
        "name",
        "full_name",
        "owner_name",
        "mechanic_name",
        "nickname",
        "address",
        "adres",
        "city",
        "district",
        "il",
        "ilce",
        "location_geography",
        "branch_name",
        "user_id",
        "owner_user_id",
        "case_id",
        "vehicle_id",
        "mechanic_id",
        "branch_id",
        "diagnosis_summary",
        "work_summary",
        "body",
        "notes",
        "created_at",
    }
)

_PATTERNS: dict[str, re.Pattern[str]] = {
    "email": re.compile(r"[\w.%+-]+@[\w-]+(?:\.[\w-]+)+"),
    "phone": re.compile(r"(?<![\w.])\+?\d[\d\s().-]{8,}\d(?![\w.])"),
    "vin": re.compile(r"(?i)(?<![A-Z0-9])(?=[A-HJ-NPR-Z0-9]*\d)[A-HJ-NPR-Z0-9]{17}(?![A-Z0-9])"),
    "plate": re.compile(
        r"(?i)(?<![\w.-])(?:0[1-9]|[1-7]\d|8[01])[\s-]?"
        r"(?:[A-Z][\s-]?\d{4,5}|[A-Z]{2}[\s-]?\d{3,4}|[A-Z]{3}[\s-]?\d{2,3})(?![\w-])"
    ),
    "location": re.compile(
        r"(?i)(?<![\w.])-?\d{1,3}\.\d{3,}\s*[,;/]\s*-?\d{1,3}\.\d{3,}(?![\w.])"
        r"|\bPOINT\s*Z?\s*\(|\b(?:lat|lon|lng|latitude|longitude|enlem|boylam)\s*[:=]"
    ),
}

# Knowledge-base identifiers are UUIDs whose digit runs could resemble phone numbers.
_UUID_FIELDS = frozenset({"confirmed_fault_id", "fault_id"})
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_VERSIONS = {
    "engine_version": re.compile(r"^\d+(?:\.\d+)*\+[0-9A-Za-z._-]{1,20}\.[0-9a-f]{8}$"),
    "kb_version": re.compile(r"^kb-\d{6,}$"),
}


def _structured(name: str, item: Any) -> bool:
    if not isinstance(item, str):
        return False
    if name in _UUID_FIELDS:
        return bool(_UUID.match(item))
    version = _VERSIONS.get(name)
    return version is not None and bool(version.match(item))


class PrivacyError(RuntimeError):
    """Raised when an export would contain personal data."""

    def __init__(self, findings: Iterable[str]) -> None:
        self.findings = tuple(sorted(set(findings)))
        super().__init__("personal data detected: " + ", ".join(self.findings))


def letters(digest: str) -> str:
    return digest.translate(_LETTERS)


class Pseudonymizer:
    def __init__(self, salt: str) -> None:
        if len(salt) < MIN_SALT_LENGTH:
            raise ValueError(f"ML_EXPORT_SALT must be at least {MIN_SALT_LENGTH} characters")
        self._salt = salt.encode()

    def ref(self, kind: str, value: uuid.UUID | str) -> str:
        message = f"{kind}:{value}".encode()
        digest = hmac.new(self._salt, message, hashlib.sha256).hexdigest()
        return f"{kind}_{letters(digest[:32])}"


def _fold(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _compact(value: str) -> str:
    return re.sub(r"[\W_]+", "", _fold(value))


class KnownIdentifiers:
    """Exact personal values of the people behind a record."""

    def __init__(self, values: Iterable[str | None]) -> None:
        self._values: list[tuple[str, str]] = []
        for value in values:
            if not value:
                continue
            folded, compact = _fold(value), _compact(value)
            if len(compact) >= 3:
                self._values.append((folded, compact))

    def found_in(self, text: str) -> bool:
        folded, compact = _fold(text), _compact(text)
        for value, value_compact in self._values:
            if re.search(rf"(?<!\w){re.escape(value)}(?!\w)", folded):
                return True
            if len(value_compact) >= 6 and value_compact in compact:
                return True
        return False


def scan(value: Any, known: KnownIdentifiers | None = None) -> set[str]:
    """Kinds of personal data found in ``value``; the values themselves are not returned."""
    findings: set[str] = set()
    if isinstance(value, Mapping):
        for key, item in value.items():
            name = str(key)
            if name.lower() in FORBIDDEN_KEYS or is_sensitive_key(name):
                findings.add("forbidden_field")
            if _structured(name, item):
                if known is not None and known.found_in(item):
                    findings.add("known_identifier")
                continue
            findings |= scan(item, known)
    elif isinstance(value, list | tuple):
        for item in value:
            findings |= scan(item, known)
    elif isinstance(value, str):
        for kind, pattern in _PATTERNS.items():
            for match in pattern.finditer(value):
                if kind == "phone" and sum(ch.isdigit() for ch in match.group()) < 10:
                    continue
                findings.add(kind)
                break
        if redact_text(value) != value:
            findings.add("redaction_pattern")
        if known is not None and known.found_in(value):
            findings.add("known_identifier")
    return findings


def ensure_clean(value: Any, known: KnownIdentifiers | None = None) -> None:
    findings = scan(value, known)
    if findings:
        raise PrivacyError(findings)
