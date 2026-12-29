"""SMS adapter (ADR-005). No real provider has been chosen yet (OD-22)."""

import hashlib
import hmac
import logging
import secrets
import uuid
from collections import deque
from dataclasses import dataclass
from typing import Protocol

from app.core.config import Settings

logger = logging.getLogger(__name__)


class SmsUnavailable(Exception):
    """No SMS provider is available."""


@dataclass(frozen=True, repr=False)
class SmsMessage:
    to: str
    body: str


class SmsSender(Protocol):
    def send(self, message: SmsMessage) -> None: ...


class InMemorySmsSender:
    """Development/test adapter. Nothing leaves the process."""

    def __init__(self, maxlen: int = 100) -> None:
        self.outbox: deque[SmsMessage] = deque(maxlen=maxlen)

    def send(self, message: SmsMessage) -> None:
        self.outbox.append(message)
        logger.info("sms_captured_by_fake_adapter")


class UnconfiguredSmsSender:
    def send(self, message: SmsMessage) -> None:
        logger.warning("sms_provider_not_configured")
        raise SmsUnavailable


def build_sms_sender(settings: Settings) -> SmsSender:
    provider = settings.sms_provider
    if provider == "fake" or (provider == "auto" and settings.is_development):
        return InMemorySmsSender()
    return UnconfiguredSmsSender()


class CodeHasher:
    """Keyed digest for short one-time codes."""

    def __init__(self, key: bytes) -> None:
        self._key = key

    def digest(self, verification_id: uuid.UUID, code: str) -> str:
        payload = f"phone-code:{verification_id}:{code}".encode()
        return hmac.new(self._key, payload, hashlib.sha256).hexdigest()

    def matches(self, verification_id: uuid.UUID, code: str, expected: str) -> bool:
        return hmac.compare_digest(self.digest(verification_id, code), expected)


def build_code_hasher(settings: Settings) -> CodeHasher:
    configured = settings.attachment_signing_key.get_secret_value().strip()
    if not configured:
        return CodeHasher(secrets.token_bytes(32))
    derived = hmac.new(configured.encode(), b"phone-verification", hashlib.sha256).digest()
    return CodeHasher(derived)


def generate_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"
