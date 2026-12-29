import logging
from collections import deque
from dataclasses import dataclass
from typing import Protocol

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    body: str


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class InMemoryEmailSender:
    """Development/test adapter (ADR-005). Nothing leaves the process."""

    def __init__(self, maxlen: int = 100) -> None:
        self.outbox: deque[EmailMessage] = deque(maxlen=maxlen)

    def send(self, message: EmailMessage) -> None:
        self.outbox.append(message)
        logger.info("email_captured_by_fake_adapter")


class UnconfiguredEmailSender:
    """Used outside development/test until an e-mail provider is chosen (OD-23)."""

    def send(self, message: EmailMessage) -> None:
        logger.warning("email_provider_not_configured")


def build_email_sender(environment: str) -> EmailSender:
    if environment in {"development", "test"}:
        return InMemoryEmailSender()
    return UnconfiguredEmailSender()
