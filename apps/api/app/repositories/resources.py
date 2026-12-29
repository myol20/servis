import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, Base, BranchMechanic, Mechanic


class ResourceRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def get[T: Base](self, model: type[T], resource_id: uuid.UUID) -> T | None:
        return self._db.get(model, resource_id)

    def get_mechanic_for_user(self, user_id: uuid.UUID) -> Mechanic | None:
        return self._db.scalar(select(Mechanic).where(Mechanic.user_id == user_id))

    def mechanic_branch_ids(self, mechanic_id: uuid.UUID) -> frozenset[uuid.UUID]:
        rows = self._db.scalars(
            select(BranchMechanic.branch_id).where(BranchMechanic.mechanic_id == mechanic_id)
        )
        return frozenset(rows)


class AuditRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, entry: AuditLog) -> None:
        self._db.add(entry)
