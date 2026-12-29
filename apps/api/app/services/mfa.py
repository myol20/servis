import hmac
import logging
import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core import totp
from app.core.config import Settings
from app.core.encryption import DecryptionError, FieldCipher
from app.core.errors import AppError, forbidden
from app.core.rate_limit import Limit, RateLimiter
from app.core.security import PasswordHasher, hash_token
from app.models import AuthSession, MfaCredential, RoleName, User
from app.models.base import utcnow
from app.repositories.auth import MfaRepository, SessionRepository
from app.services.audit import AuditAction, record_audit

logger = logging.getLogger(__name__)

MFA_ROLES = (
    RoleName.PLATFORM_ADMIN,
    RoleName.SERVICE_MANAGER,
    RoleName.TECHNICAL_EDITOR,
    RoleName.MECHANIC,
)
RECOVERY_CODE_COUNT = 10


def mfa_required(settings: Settings, user: User) -> bool:
    return settings.mfa_enforced and user.has_role(*MFA_ROLES)


def mfa_pending(settings: Settings, session: AuthSession) -> bool:
    if session.mfa_verified_at is not None:
        return False
    user = session.user
    return mfa_required(settings, user) or user.mfa_enabled


def ensure_mfa(settings: Settings, session: AuthSession) -> None:
    if mfa_pending(settings, session):
        raise forbidden(
            "Bu işlem için iki adımlı doğrulamayı tamamlamanız gerekiyor.", "mfa_required"
        )


def _context(user_id: uuid.UUID) -> str:
    return f"mfa:{user_id}"


def _invalid_code() -> AppError:
    return AppError("invalid_mfa_code", "Doğrulama kodu geçersiz.", 400)


@dataclass(frozen=True)
class MfaState:
    required: bool
    enabled: bool
    verified: bool


@dataclass(frozen=True)
class MfaEnrollment:
    secret: str
    otpauth_uri: str


class MfaService:
    def __init__(
        self,
        db: Session,
        settings: Settings,
        cipher: FieldCipher,
        hasher: PasswordHasher,
        limiter: RateLimiter,
    ) -> None:
        self._db = db
        self._settings = settings
        self._cipher = cipher
        self._hasher = hasher
        self._limiter = limiter
        self._repo = MfaRepository(db)

    def _limit(self, user: User) -> Limit:
        return Limit("mfa:user", str(user.id), self._settings.mfa_max_failures_per_user)

    def state(self, session: AuthSession) -> MfaState:
        credential = self._repo.get(session.user_id)
        return MfaState(
            required=mfa_required(self._settings, session.user),
            enabled=credential is not None and credential.confirmed_at is not None,
            verified=session.mfa_verified_at is not None,
        )

    def _secret(self, credential: MfaCredential) -> str:
        try:
            return self._cipher.decrypt(credential.secret_encrypted, _context(credential.user_id))
        except DecryptionError:
            logger.error("mfa_secret_unreadable", extra={"user_id": str(credential.user_id)})
            raise AppError(
                "mfa_unavailable", "İki adımlı doğrulama şu anda kullanılamıyor.", 503
            ) from None

    def enroll(self, session: AuthSession, password: str) -> MfaEnrollment:
        user = session.user
        limit = self._limit(user)
        self._limiter.consume(limit)
        if not self._hasher.verify(user.password_hash, password):
            raise AppError("invalid_credentials", "Parola hatalı.", 400)
        self._limiter.refund(limit)
        if not self._cipher.available:
            raise AppError(
                "mfa_unavailable",
                "İki adımlı doğrulama kurulamıyor: şifreleme anahtarı tanımlı değil.",
                503,
            )
        existing = self._repo.get(user.id, lock=True)
        if existing is not None:
            if existing.confirmed_at is not None:
                raise AppError("mfa_already_enabled", "İki adımlı doğrulama zaten etkin.", 409)
            self._repo.delete(existing)
        secret = totp.generate_secret()
        self._repo.add(
            MfaCredential(
                user_id=user.id,
                secret_encrypted=self._cipher.encrypt(secret, _context(user.id)),
                recovery_code_hashes=[],
            )
        )
        self._db.commit()
        uri = totp.provisioning_uri(secret, user.email, self._settings.mfa_issuer)
        return MfaEnrollment(secret, uri)

    def _accept_totp(self, credential: MfaCredential, code: str) -> bool:
        step = totp.match_step(self._secret(credential), code)
        if step is None:
            return False
        if credential.last_used_step is not None and step <= credential.last_used_step:
            return False
        credential.last_used_step = step
        return True

    def _accept_recovery(self, credential: MfaCredential, code: str) -> bool:
        digest = hash_token(totp.normalize_recovery_code(code))
        remaining = [
            h for h in credential.recovery_code_hashes if not hmac.compare_digest(h, digest)
        ]
        if len(remaining) == len(credential.recovery_code_hashes):
            return False
        credential.recovery_code_hashes = remaining
        record_audit(
            self._db,
            AuditAction.MFA_RECOVERY_USED,
            actor_user_id=credential.user_id,
            entity_type="user",
            entity_id=credential.user_id,
            metadata={"remaining": len(remaining)},
        )
        return True

    def confirm(self, session: AuthSession, code: str) -> list[str]:
        user = session.user
        limit = self._limit(user)
        self._limiter.consume(limit)
        credential = self._repo.get(user.id, lock=True)
        if credential is None or credential.confirmed_at is not None:
            raise AppError("mfa_not_pending", "Onay bekleyen bir kurulum yok.", 409)
        if not self._accept_totp(credential, code):
            raise _invalid_code()
        codes = [totp.generate_recovery_code() for _ in range(RECOVERY_CODE_COUNT)]
        credential.recovery_code_hashes = [
            hash_token(totp.normalize_recovery_code(item)) for item in codes
        ]
        now = utcnow()
        credential.confirmed_at = now
        # Other sessions were opened before the second factor existed.
        SessionRepository(self._db).revoke_all_for_user(user.id, now)
        self._db.refresh(session)
        session.revoked_at = None
        session.mfa_verified_at = now
        record_audit(
            self._db,
            AuditAction.MFA_ENABLED,
            actor_user_id=user.id,
            entity_type="user",
            entity_id=user.id,
        )
        self._db.commit()
        self._limiter.reset(limit)
        return codes

    def verify(self, session: AuthSession, code: str) -> None:
        user = session.user
        limit = self._limit(user)
        self._limiter.consume(limit)
        credential = self._repo.get(user.id, lock=True)
        if credential is None or credential.confirmed_at is None:
            raise AppError("mfa_not_enabled", "İki adımlı doğrulama etkin değil.", 409)
        if not (self._accept_totp(credential, code) or self._accept_recovery(credential, code)):
            logger.info("mfa_failed", extra={"user_id": str(user.id)})
            raise _invalid_code()
        session.mfa_verified_at = utcnow()
        record_audit(
            self._db,
            AuditAction.MFA_VERIFIED,
            actor_user_id=user.id,
            entity_type="auth_session",
            entity_id=session.id,
        )
        self._db.commit()
        self._limiter.reset(limit)

    def disable(self, session: AuthSession, code: str) -> None:
        user = session.user
        if mfa_required(self._settings, user):
            raise forbidden("Rolünüz için iki adımlı doğrulama zorunludur.", "mfa_mandatory")
        limit = self._limit(user)
        self._limiter.consume(limit)
        credential = self._repo.get(user.id, lock=True)
        if credential is None or credential.confirmed_at is None:
            raise AppError("mfa_not_enabled", "İki adımlı doğrulama etkin değil.", 409)
        if not (self._accept_totp(credential, code) or self._accept_recovery(credential, code)):
            raise _invalid_code()
        self._repo.delete(credential)
        session.mfa_verified_at = None
        record_audit(
            self._db,
            AuditAction.MFA_DISABLED,
            actor_user_id=user.id,
            entity_type="user",
            entity_id=user.id,
        )
        self._db.commit()
        self._limiter.reset(limit)
