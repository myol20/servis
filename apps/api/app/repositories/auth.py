import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import AuthSession, MfaCredential, PasswordResetToken, Role, RoleName, User


class UserRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get(self, user_id: uuid.UUID) -> User | None:
        return self._db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self._db.scalar(select(User).where(User.email == email))

    def add(self, user: User) -> None:
        self._db.add(user)
        self._db.flush()

    def get_role(self, name: RoleName) -> Role:
        role = self._db.scalar(select(Role).where(Role.name == name.value))
        if role is None:
            raise RuntimeError("Role catalogue is missing; run database migrations")
        return role


class SessionRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, session: AuthSession) -> None:
        self._db.add(session)
        self._db.flush()

    def get_by_token_hash(self, token_hash: str) -> AuthSession | None:
        return self._db.scalar(select(AuthSession).where(AuthSession.token_hash == token_hash))

    def revoke_all_for_user(self, user_id: uuid.UUID, now: datetime) -> None:
        self._db.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )


class PasswordResetRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, token: PasswordResetToken) -> None:
        self._db.add(token)
        self._db.flush()

    def get_usable(self, token_hash: str, now: datetime) -> PasswordResetToken | None:
        return self._db.scalar(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == token_hash,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > now,
            )
        )

    def consume(self, token_id: uuid.UUID, now: datetime) -> bool:
        """Mark the token used; only one concurrent caller can succeed."""
        consumed = self._db.scalar(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.id == token_id,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > now,
            )
            .values(used_at=now)
            .returning(PasswordResetToken.id)
        )
        return consumed is not None

    def invalidate_for_user(self, user_id: uuid.UUID, now: datetime) -> None:
        self._db.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user_id, PasswordResetToken.used_at.is_(None))
            .values(used_at=now)
        )


class MfaRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get(self, user_id: uuid.UUID, *, lock: bool = False) -> MfaCredential | None:
        query = select(MfaCredential).where(MfaCredential.user_id == user_id)
        if lock:
            query = query.with_for_update()
        return self._db.scalar(query)

    def add(self, credential: MfaCredential) -> None:
        self._db.add(credential)
        self._db.flush()

    def delete(self, credential: MfaCredential) -> None:
        self._db.delete(credential)
        self._db.flush()
