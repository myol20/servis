import hashlib
import secrets

from argon2 import PasswordHasher as Argon2Hasher
from argon2 import Type
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import Settings
from app.core.errors import AppError

PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128

_COMMON_PASSWORDS = frozenset(
    {
        "123456789012",
        "1234567890123",
        "password1234",
        "password12345",
        "qwertyuiopas",
        "qwerty123456",
        "parola123456",
        "sifre1234567",
        "galatasaray1905",
        "fenerbahce1907",
        "besiktas1903",
        "trabzonspor1967",
        "administrator",
        "iloveyou1234",
    }
)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_password(password: str, email: str) -> None:
    lowered = password.lower()
    local_part = email.split("@", 1)[0].lower()
    problem: str | None = None
    if len(password) < PASSWORD_MIN_LENGTH:
        problem = f"Parola en az {PASSWORD_MIN_LENGTH} karakter olmalıdır."
    elif len(password) > PASSWORD_MAX_LENGTH:
        problem = f"Parola en fazla {PASSWORD_MAX_LENGTH} karakter olabilir."
    elif len(set(password)) < 5 or lowered in _COMMON_PASSWORDS:
        problem = "Bu parola çok yaygın veya tahmin edilebilir. Başka bir parola seçin."
    elif len(local_part) >= 4 and local_part in lowered:
        problem = "Parola e-posta adresinizi içermemelidir."
    if problem:
        raise AppError("weak_password", problem, 422)


class PasswordHasher:
    def __init__(self, settings: Settings) -> None:
        self._hasher = Argon2Hasher(
            time_cost=settings.argon2_time_cost,
            memory_cost=settings.argon2_memory_cost,
            parallelism=settings.argon2_parallelism,
            type=Type.ID,
        )
        self._dummy_hash = self._hasher.hash(secrets.token_urlsafe(16))

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, password_hash: str | None, password: str) -> bool:
        """Verify a password; unknown accounts still pay the hashing cost."""
        try:
            self._hasher.verify(password_hash or self._dummy_hash, password)
        except (VerificationError, InvalidHashError):
            return False
        return password_hash is not None

    def needs_rehash(self, password_hash: str) -> bool:
        return self._hasher.check_needs_rehash(password_hash)


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    # Tokens carry 256 bits of entropy, so a fast digest is sufficient.
    return hashlib.sha256(token.encode()).hexdigest()
