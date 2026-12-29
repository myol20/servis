import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, unauthorized
from app.core.rate_limit import Limit, RateLimiter
from app.core.security import PasswordHasher, generate_token, hash_token, validate_password
from app.models import AuthSession, PasswordResetToken, RoleName, User, UserRole, UserStatus
from app.models.base import utcnow
from app.repositories.auth import PasswordResetRepository, SessionRepository, UserRepository
from app.schemas.auth import RegisterRequest
from app.services.access import get_owned_or_404
from app.services.audit import AuditAction, record_audit
from app.services.email import EmailMessage
from app.services.mfa import mfa_required

logger = logging.getLogger(__name__)

EmailDispatcher = Callable[[EmailMessage], None]
_LAST_SEEN_RESOLUTION = timedelta(minutes=1)


def _invalid_credentials() -> AppError:
    return unauthorized("E-posta veya parola hatalı.", "invalid_credentials")


def _invalid_reset_token() -> AppError:
    return AppError("invalid_reset_token", "Sıfırlama bağlantısı geçersiz veya süresi dolmuş.", 400)


@dataclass(frozen=True)
class LoginResult:
    user: User
    token: str
    mfa_pending: bool = False


class AuthService:
    def __init__(
        self,
        db: Session,
        settings: Settings,
        hasher: PasswordHasher,
        limiter: RateLimiter,
        dispatch_email: EmailDispatcher,
    ) -> None:
        self._db = db
        self._settings = settings
        self._hasher = hasher
        self._limiter = limiter
        self._dispatch_email = dispatch_email
        self._users = UserRepository(db)
        self._sessions = SessionRepository(db)
        self._resets = PasswordResetRepository(db)

    def register(self, data: RegisterRequest, client_ip: str) -> None:
        """Create an account. Existing addresses get the same outcome for the caller."""
        self._limiter.consume(Limit("register:ip", client_ip, self._settings.register_max_per_ip))
        password = data.password.get_secret_value()
        validate_password(password, data.email)
        password_hash = self._hasher.hash(password)

        if self._users.get_by_email(data.email) is not None:
            self._notify_existing_account(data.email)
            return

        user = User(
            name=data.name.strip(),
            email=data.email,
            phone=data.phone,
            password_hash=password_hash,
            status=UserStatus.ACTIVE.value,
            user_roles=[UserRole(role=self._users.get_role(RoleName.VEHICLE_OWNER))],
        )
        try:
            self._users.add(user)
        except IntegrityError:
            self._db.rollback()
            self._notify_existing_account(data.email)
            return
        record_audit(
            self._db,
            AuditAction.USER_REGISTERED,
            actor_user_id=user.id,
            entity_type="user",
            entity_id=user.id,
        )
        self._db.commit()
        logger.info("user_registered", extra={"user_id": str(user.id)})

    def _notify_existing_account(self, email: str) -> None:
        self._dispatch_email(
            EmailMessage(
                to=email,
                subject="Hesabınız için kayıt denemesi",
                body=(
                    "Bu e-posta adresiyle yeni bir hesap oluşturma denemesi yapıldı. "
                    "Hesabınız zaten mevcut. Parolanızı unuttuysanız sıfırlayabilirsiniz."
                ),
            )
        )

    def _login_limits(self, email: str, client_ip: str) -> tuple[Limit, Limit, Limit]:
        s = self._settings
        return (
            Limit("login:pair", f"{client_ip}|{email}", s.login_max_failures_per_pair),
            Limit("login:account", email, s.login_max_failures_per_account),
            Limit("login:ip", client_ip, s.login_max_failures_per_ip),
        )

    def login(
        self, email: str, password: str, client_ip: str, previous_token: str | None = None
    ) -> LoginResult:
        pair, account, ip = self._login_limits(email, client_ip)
        # Counted up front so concurrent attempts cannot slip past the limit.
        self._limiter.consume(pair, account, ip)

        user = self._users.get_by_email(email)
        valid = self._hasher.verify(user.password_hash if user else None, password)
        if user is None or not valid or user.status != UserStatus.ACTIVE.value:
            logger.info("login_failed")
            raise _invalid_credentials()

        self._limiter.reset(pair, account)
        self._limiter.refund(ip)

        now = utcnow()
        if self._hasher.needs_rehash(user.password_hash):
            user.password_hash = self._hasher.hash(password)
        if previous_token:
            previous = self._sessions.get_by_token_hash(hash_token(previous_token))
            if previous is not None and previous.revoked_at is None:
                previous.revoked_at = now

        token = generate_token()
        session = AuthSession(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=now + timedelta(minutes=self._settings.session_ttl_minutes),
            last_seen_at=now,
        )
        self._sessions.add(session)
        record_audit(
            self._db,
            AuditAction.LOGIN,
            actor_user_id=user.id,
            entity_type="auth_session",
            entity_id=session.id,
        )
        self._db.commit()
        logger.info("login_succeeded", extra={"user_id": str(user.id)})
        pending = mfa_required(self._settings, user) or user.mfa_enabled
        return LoginResult(user=user, token=token, mfa_pending=pending)

    def authenticate(self, token: str | None) -> AuthSession:
        if not token or len(token) > 256:
            raise unauthorized()
        session = self._sessions.get_by_token_hash(hash_token(token))
        now = utcnow()
        idle_limit = timedelta(minutes=self._settings.session_idle_minutes)
        if (
            session is None
            or session.revoked_at is not None
            or session.expires_at <= now
            or session.last_seen_at + idle_limit <= now
            or session.user.status != UserStatus.ACTIVE.value
        ):
            raise unauthorized()
        if now - session.last_seen_at >= _LAST_SEEN_RESOLUTION:
            session.last_seen_at = now
            self._db.commit()
        return session

    def logout(self, session: AuthSession, user: User) -> None:
        owned = get_owned_or_404(session, user)
        owned.revoked_at = utcnow()
        record_audit(
            self._db,
            AuditAction.LOGOUT,
            actor_user_id=user.id,
            entity_type="auth_session",
            entity_id=owned.id,
        )
        self._db.commit()
        logger.info("logout", extra={"user_id": str(user.id)})

    def forgot_password(self, email: str, client_ip: str) -> None:
        s = self._settings
        self._limiter.consume(
            Limit("forgot:ip", client_ip, s.forgot_password_max_per_ip),
            Limit("forgot:account", email, s.forgot_password_max_per_account),
        )
        token = generate_token()
        token_hash = hash_token(token)
        user = self._users.get_by_email(email)
        if user is None or user.status != UserStatus.ACTIVE.value:
            return

        now = utcnow()
        self._resets.invalidate_for_user(user.id, now)
        reset = PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=now + timedelta(minutes=s.password_reset_ttl_minutes),
        )
        self._resets.add(reset)
        record_audit(
            self._db,
            AuditAction.RESET_REQUESTED,
            actor_user_id=None,
            entity_type="user",
            entity_id=user.id,
        )
        self._db.commit()
        # The fragment keeps the token out of server access logs and Referer headers.
        link = f"{s.password_reset_url}#token={token}"
        self._dispatch_email(
            EmailMessage(
                to=user.email,
                subject="Parola sıfırlama",
                body=(
                    f"Parolanızı sıfırlamak için bağlantıyı açın: {link}\n"
                    f"Bağlantı {s.password_reset_ttl_minutes} dakika geçerlidir."
                ),
            )
        )

    def reset_password(self, token: str, new_password: str, client_ip: str) -> None:
        self._limiter.consume(
            Limit("reset:ip", client_ip, self._settings.reset_password_max_per_ip)
        )
        now = utcnow()
        reset = self._resets.get_usable(hash_token(token), now)
        if reset is None:
            raise _invalid_reset_token()
        user = self._users.get(reset.user_id)
        if user is None or user.status != UserStatus.ACTIVE.value:
            raise _invalid_reset_token()
        validate_password(new_password, user.email)
        password_hash = self._hasher.hash(new_password)

        now = utcnow()
        if not self._resets.consume(reset.id, now):
            self._db.rollback()
            raise _invalid_reset_token()
        user.password_hash = password_hash
        self._resets.invalidate_for_user(user.id, now)
        self._sessions.revoke_all_for_user(user.id, now)
        record_audit(
            self._db,
            AuditAction.RESET_COMPLETED,
            actor_user_id=user.id,
            entity_type="user",
            entity_id=user.id,
        )
        self._db.commit()
        pair, account, _ = self._login_limits(user.email, client_ip)
        self._limiter.reset(pair, account)
        logger.info("password_reset", extra={"user_id": str(user.id)})
