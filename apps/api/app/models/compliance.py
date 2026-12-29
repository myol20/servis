import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, column, event
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapped, Mapper, mapped_column

from app.models.base import Base, CreatedAt, JsonType, UUIDPrimaryKey, utcnow
from app.models.enums import ConsentPurpose
from app.models.knowledge import ImmutableRecordError

_ACTIVE_ML_CONSENT = (column("purpose") == ConsentPurpose.ML_TRAINING_DATA.value) & column(
    "withdrawn_at"
).is_(None)
_ACTIVE_ANALYTICS_CONSENT = (column("purpose") == ConsentPurpose.ANALYTICS.value) & column(
    "withdrawn_at"
).is_(None)


class Consent(UUIDPrimaryKey, Base):
    __tablename__ = "consents"
    __table_args__ = (
        CheckConstraint(
            "withdrawn_at IS NULL OR withdrawn_at >= granted_at", name="withdrawn_after_granted"
        ),
        Index("ix_consents_user_id_purpose", "user_id", "purpose"),
        # At most one active ML training consent per user; absence means not granted.
        Index(
            "uq_consents_active_ml_training_data",
            "user_id",
            unique=True,
            postgresql_where=_ACTIVE_ML_CONSENT,
            sqlite_where=_ACTIVE_ML_CONSENT,
        ),
        Index(
            "uq_consents_active_analytics",
            "user_id",
            unique=True,
            postgresql_where=_ACTIVE_ANALYTICS_CONSENT,
            sqlite_where=_ACTIVE_ANALYTICS_CONSENT,
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[str] = mapped_column(String(64))
    policy_version: Mapped[str] = mapped_column(String(32))
    granted_at: Mapped[datetime] = mapped_column(default=utcnow)
    withdrawn_at: Mapped[datetime | None]


class AuditLog(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_entity_type_entity_id", "entity_type", "entity_id"),
        Index("ix_audit_logs_created_at", "created_at"),
    )

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    action: Mapped[str] = mapped_column(String(64))
    entity_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[uuid.UUID | None]
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)


def _reject_audit_change(_: Mapper[Any], __: Connection, target: AuditLog) -> None:
    # Database triggers installed by migration 0009_faz10 enforce the same rule.
    raise ImmutableRecordError(f"{target.__tablename__} records are immutable")


event.listen(AuditLog, "before_update", _reject_audit_change)
event.listen(AuditLog, "before_delete", _reject_audit_change)
