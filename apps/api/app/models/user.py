import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    LargeBinary,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, JsonType, UUIDPrimaryKey, enum_check, utcnow
from app.models.enums import RoleName, UserStatus


class Role(UUIDPrimaryKey, Base):
    __tablename__ = "roles"
    __table_args__ = (enum_check("name", RoleName),)

    name: Mapped[str] = mapped_column(String(32), unique=True)


class UserRole(UUIDPrimaryKey, Base):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"), index=True
    )
    granted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    granted_at: Mapped[datetime] = mapped_column(default=utcnow)

    role: Mapped[Role] = relationship(lazy="joined")


class User(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "users"
    __table_args__ = (
        enum_check("status", UserStatus),
        CheckConstraint("email = lower(email)", name="email_lowercase"),
    )

    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    phone: Mapped[str | None] = mapped_column(String(32))
    password_hash: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(
        String(16), default=UserStatus.ACTIVE.value, server_default=UserStatus.ACTIVE.value
    )
    # Set when the account holder deleted the account; the row stays as an anonymized tombstone.
    deleted_at: Mapped[datetime | None]

    user_roles: Mapped[list[UserRole]] = relationship(
        foreign_keys=[UserRole.user_id], cascade="all, delete-orphan", lazy="selectin"
    )
    mfa_credential: Mapped["MfaCredential | None"] = relationship(
        lazy="selectin", viewonly=True, uselist=False
    )

    @property
    def mfa_enabled(self) -> bool:
        return self.mfa_credential is not None and self.mfa_credential.confirmed_at is not None

    @property
    def roles(self) -> frozenset[str]:
        return frozenset(link.role.name for link in self.user_roles)

    def has_role(self, *roles: RoleName) -> bool:
        return any(role.value in self.roles for role in roles)


class AuthSession(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "auth_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime]
    last_seen_at: Mapped[datetime] = mapped_column(default=utcnow)
    revoked_at: Mapped[datetime | None]
    mfa_verified_at: Mapped[datetime | None]

    user: Mapped[User] = relationship(lazy="joined")


class MfaCredential(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "mfa_credentials"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    # AES-256-GCM ciphertext of the base32 TOTP secret.
    secret_encrypted: Mapped[bytes] = mapped_column(LargeBinary)
    confirmed_at: Mapped[datetime | None]
    # Last accepted TOTP time step, so a code cannot be replayed.
    last_used_step: Mapped[int | None] = mapped_column(BigInteger)
    recovery_code_hashes: Mapped[list[str]] = mapped_column(JsonType, default=list)


class PasswordResetToken(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "password_reset_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]
