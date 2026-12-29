"""Attachment validation and signed, time-limited download URLs."""

import hashlib
import hmac
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from app.core.config import Settings
from app.core.errors import AppError


def _jpeg(data: bytes) -> bool:
    return data.startswith(b"\xff\xd8\xff")


def _png(data: bytes) -> bool:
    return data.startswith(b"\x89PNG\r\n\x1a\n")


def _webp(data: bytes) -> bool:
    return data[:4] == b"RIFF" and data[8:12] == b"WEBP"


def _wav(data: bytes) -> bool:
    return data[:4] == b"RIFF" and data[8:12] == b"WAVE"


def _ogg(data: bytes) -> bool:
    return data.startswith(b"OggS")


def _mp3(data: bytes) -> bool:
    if data.startswith(b"ID3"):
        return True
    # MPEG audio frame sync with a valid layer.
    return len(data) > 1 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0 and data[1] & 0x06 != 0


def _m4a(data: bytes) -> bool:
    return data[4:8] == b"ftyp" and data[8:12] in {b"M4A ", b"M4B ", b"mp42"}


def _webm(data: bytes) -> bool:
    return data.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in data[:64]


@dataclass(frozen=True)
class MediaFormat:
    media_type: str
    extensions: tuple[str, ...]
    matches: Callable[[bytes], bool]
    aliases: tuple[str, ...] = ()


MEDIA_FORMATS = (
    MediaFormat("image/jpeg", ("jpg", "jpeg"), _jpeg),
    MediaFormat("image/png", ("png",), _png),
    MediaFormat("image/webp", ("webp",), _webp),
    MediaFormat("audio/mpeg", ("mp3",), _mp3, ("audio/mp3",)),
    MediaFormat("audio/wav", ("wav",), _wav, ("audio/x-wav", "audio/wave", "audio/vnd.wave")),
    MediaFormat("audio/ogg", ("ogg", "oga", "opus"), _ogg, ("audio/opus",)),
    MediaFormat("audio/mp4", ("m4a",), _m4a, ("audio/x-m4a", "audio/m4a")),
    MediaFormat("audio/webm", ("webm", "weba"), _webm),
)

_BY_TYPE = {name: fmt for fmt in MEDIA_FORMATS for name in (fmt.media_type, *fmt.aliases)}
_BY_EXTENSION = {ext: fmt for fmt in MEDIA_FORMATS for ext in fmt.extensions}


def media_types() -> list[str]:
    return [fmt.media_type for fmt in MEDIA_FORMATS]


def extensions() -> list[str]:
    return sorted(_BY_EXTENSION)


def extension_for(media_type: str) -> str:
    return _BY_TYPE[media_type].extensions[0]


def too_large(limit: int) -> AppError:
    return AppError(
        "attachment_too_large",
        f"Dosya en fazla {limit // (1024 * 1024) or 1} MB olabilir.",
        413,
    )


def validate_attachment(content: bytes, content_type: str, extension: str, limit: int) -> str:
    """Return the canonical media type when type, extension and content agree."""
    declared = content_type.split(";", 1)[0].strip().lower()
    fmt = _BY_TYPE.get(declared)
    ext = extension.strip().lower().lstrip(".")
    if fmt is None or ext not in _BY_EXTENSION:
        raise AppError(
            "unsupported_media_type",
            "Yalnızca fotoğraf (JPEG, PNG, WebP) ve ses dosyaları yüklenebilir.",
            415,
        )
    if not content:
        raise AppError("empty_attachment", "Dosya boş.", 422)
    if len(content) > limit:
        raise too_large(limit)
    if _BY_EXTENSION[ext] is not fmt or not fmt.matches(content):
        raise AppError(
            "attachment_content_mismatch",
            "Dosya içeriği bildirilen türle uyuşmuyor.",
            415,
        )
    return fmt.media_type


class UrlSigner:
    def __init__(self, key: bytes) -> None:
        self._key = key

    def sign(self, attachment_id: uuid.UUID, owner_id: uuid.UUID, expires: int) -> str:
        payload = f"attachment:{attachment_id}:{owner_id}:{expires}".encode()
        return hmac.new(self._key, payload, hashlib.sha256).hexdigest()

    def verify(
        self, attachment_id: uuid.UUID, owner_id: uuid.UUID, expires: int, signature: str
    ) -> bool:
        expected = self.sign(attachment_id, owner_id, expires)
        return hmac.compare_digest(expected.encode(), signature.encode())


def build_url_signer(settings: Settings) -> UrlSigner:
    configured = settings.attachment_signing_key.get_secret_value().strip()
    if not configured:
        if settings.environment not in {"development", "test"}:
            raise ValueError("ATTACHMENT_SIGNING_KEY is required outside development/test")
        return UrlSigner(secrets.token_bytes(32))
    if len(configured) < 32:
        raise ValueError("ATTACHMENT_SIGNING_KEY must be at least 32 characters")
    return UrlSigner(configured.encode())
