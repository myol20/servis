import base64
import binascii
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import Settings
from app.core.errors import AppError

_VERSION = b"\x01"
_NONCE_SIZE = 12
_KEY_SIZE = 32
MASK_PREFIX = "••••"


class DecryptionError(Exception):
    """Ciphertext could not be authenticated with the configured key."""


class FieldCipher:
    """AES-256-GCM encryption for vehicle identifiers."""

    def __init__(self, key: bytes | None) -> None:
        self._aead = AESGCM(key) if key is not None else None

    @property
    def available(self) -> bool:
        return self._aead is not None

    def encrypt(self, plaintext: str, context: str) -> bytes:
        if self._aead is None:
            raise AppError(
                "encryption_unavailable",
                "VIN ve plaka şu anda güvenli şekilde saklanamıyor. Bu alanları boş bırakın.",
                503,
            )
        nonce = os.urandom(_NONCE_SIZE)
        sealed = self._aead.encrypt(nonce, plaintext.encode(), context.encode())
        return _VERSION + nonce + sealed

    def decrypt(self, ciphertext: bytes, context: str) -> str:
        if self._aead is None or not ciphertext.startswith(_VERSION):
            raise DecryptionError
        nonce = ciphertext[1 : 1 + _NONCE_SIZE]
        try:
            opened = self._aead.decrypt(nonce, ciphertext[1 + _NONCE_SIZE :], context.encode())
        except (InvalidTag, ValueError):
            raise DecryptionError from None
        return opened.decode()


def build_field_cipher(settings: Settings) -> FieldCipher:
    encoded = settings.vehicle_data_encryption_key.get_secret_value().strip()
    if not encoded:
        if settings.environment not in {"development", "test"}:
            raise ValueError("VEHICLE_DATA_ENCRYPTION_KEY is required outside development/test")
        return FieldCipher(None)
    try:
        key = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("VEHICLE_DATA_ENCRYPTION_KEY must be valid base64") from None
    if len(key) != _KEY_SIZE:
        raise ValueError("VEHICLE_DATA_ENCRYPTION_KEY must decode to 32 bytes")
    return FieldCipher(key)


def mask_identifier(value: str) -> str:
    visible = value[-4:] if len(value) > 4 else ""
    return f"{MASK_PREFIX}{visible}"
