import uuid

from sqlalchemy.orm import Session

from app.core.errors import AppError, forbidden, not_found
from app.models import RoleName, User, UserRole, UserStatus
from app.models.base import utcnow
from app.repositories.auth import PasswordResetRepository, SessionRepository, UserRepository
from app.services.access import ensure_role
from app.services.audit import AuditAction, record_audit


class AdminService:
    def __init__(self, db: Session) -> None:
        self._db = db
        self._users = UserRepository(db)

    def _target(self, actor: User, user_id: uuid.UUID) -> User:
        ensure_role(actor, RoleName.PLATFORM_ADMIN)
        if actor.id == user_id:
            raise forbidden("Kendi hesabınızın rolünü veya durumunu değiştiremezsiniz.")
        target = self._users.get(user_id)
        if target is None or target.deleted_at is not None:
            raise not_found()
        return target

    def grant_role(self, actor: User, user_id: uuid.UUID, role: RoleName) -> User:
        target = self._target(actor, user_id)
        if not target.has_role(role):
            target.user_roles.append(
                UserRole(role=self._users.get_role(role), granted_by_user_id=actor.id)
            )
            record_audit(
                self._db,
                AuditAction.ROLE_GRANTED,
                actor_user_id=actor.id,
                entity_type="user",
                entity_id=target.id,
                metadata={"role": role.value},
            )
            self._db.commit()
        return target

    def revoke_role(self, actor: User, user_id: uuid.UUID, role: RoleName) -> User:
        target = self._target(actor, user_id)
        link = next((item for item in target.user_roles if item.role.name == role.value), None)
        if link is not None:
            if len(target.user_roles) == 1:
                raise AppError("last_role", "Kullanıcının son rolü kaldırılamaz.", 409)
            target.user_roles.remove(link)
            record_audit(
                self._db,
                AuditAction.ROLE_REVOKED,
                actor_user_id=actor.id,
                entity_type="user",
                entity_id=target.id,
                metadata={"role": role.value},
            )
            self._db.commit()
        return target

    def change_status(self, actor: User, user_id: uuid.UUID, status: UserStatus) -> User:
        target = self._target(actor, user_id)
        previous = target.status
        if previous != status.value:
            target.status = status.value
            if status is UserStatus.SUSPENDED:
                now = utcnow()
                SessionRepository(self._db).revoke_all_for_user(target.id, now)
                PasswordResetRepository(self._db).invalidate_for_user(target.id, now)
            record_audit(
                self._db,
                AuditAction.ADMIN_USER_STATUS_CHANGED,
                actor_user_id=actor.id,
                entity_type="user",
                entity_id=target.id,
                metadata={"previous": previous, "current": status.value},
            )
            self._db.commit()
        return target
