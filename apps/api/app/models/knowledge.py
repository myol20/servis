import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    event,
    false,
    func,
)
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapped, Mapper, mapped_column

from app.models.base import Base, CreatedAt, JsonType, UUIDPrimaryKey, enum_check, utcnow
from app.models.enums import (
    EvidenceLevel,
    FaultSeverity,
    ReleaseAction,
    ReviewDecision,
    ReviewStatus,
    SourceType,
)

SYNTHETIC_PREFIX = "SENTETİK"


class ImmutableRecordError(RuntimeError):
    """Raised when a published knowledge record is about to be changed."""


def _user_fk() -> ForeignKey:
    return ForeignKey("users.id", ondelete="RESTRICT")


def _fault_fk() -> ForeignKey:
    return ForeignKey("fault_knowledge.id", ondelete="CASCADE")


class FaultKnowledge(UUIDPrimaryKey, CreatedAt, Base):
    """Working copy of a fault record; published content lives in ``knowledge_versions``."""

    __tablename__ = "fault_knowledge"
    __table_args__ = (
        enum_check("severity", FaultSeverity),
        enum_check("review_status", ReviewStatus),
        enum_check("evidence_level", EvidenceLevel),
        CheckConstraint("revision >= 1", name="revision_positive"),
        CheckConstraint(
            "(mileage_min_km IS NULL OR mileage_min_km >= 0) "
            "AND (mileage_max_km IS NULL OR mileage_max_km >= 0) "
            "AND (mileage_min_km IS NULL OR mileage_max_km IS NULL "
            "OR mileage_min_km <= mileage_max_km)",
            name="mileage_range",
        ),
        Index("ix_fault_knowledge_review_status_updated_at", "review_status", "updated_at"),
    )

    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(16))
    verification_steps: Mapped[list[str]] = mapped_column(JsonType, default=list)
    safe_user_actions: Mapped[list[str]] = mapped_column(JsonType, default=list)
    professional_actions: Mapped[list[str]] = mapped_column(JsonType, default=list)
    review_status: Mapped[str] = mapped_column(
        String(16), default=ReviewStatus.DRAFT.value, server_default=ReviewStatus.DRAFT.value
    )
    evidence_level: Mapped[str | None] = mapped_column(String(16))
    mileage_min_km: Mapped[int | None]
    mileage_max_km: Mapped[int | None]
    fault_codes: Mapped[list[str]] = mapped_column(JsonType, default=list)
    warning_lights: Mapped[list[str]] = mapped_column(JsonType, default=list)
    is_synthetic: Mapped[bool] = mapped_column(default=False, server_default=false())
    # Number of the revision currently held in this working copy.
    revision: Mapped[int] = mapped_column(default=1, server_default="1")
    # Revision of the published snapshot the engine may use; None when nothing is live.
    active_revision: Mapped[int | None]
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(_user_fk(), index=True)
    # Users who authored the current revision; none of them may approve it.
    contributor_user_ids: Mapped[list[str]] = mapped_column(JsonType, default=list)
    submitted_at: Mapped[datetime | None]
    updated_at: Mapped[datetime] = mapped_column(
        default=utcnow, onupdate=utcnow, server_default=func.now()
    )


class FaultVariantScope(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "fault_variant_scopes"
    __table_args__ = (
        CheckConstraint(
            "(year_from IS NULL OR year_from BETWEEN 1886 AND 2100) "
            "AND (year_to IS NULL OR year_to BETWEEN 1886 AND 2100) "
            "AND (year_from IS NULL OR year_to IS NULL OR year_from <= year_to)",
            name="year_range",
        ),
        CheckConstraint(
            "engine_displacement IS NULL OR engine_displacement > 0",
            name="engine_displacement_positive",
        ),
    )

    fault_id: Mapped[uuid.UUID] = mapped_column(_fault_fk(), index=True)
    make_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vehicle_makes.id", ondelete="RESTRICT"), index=True
    )
    model_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vehicle_models.id", ondelete="RESTRICT"), index=True
    )
    variant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("vehicle_variants.id", ondelete="RESTRICT"), index=True
    )
    year_from: Mapped[int | None]
    year_to: Mapped[int | None]
    generation: Mapped[str | None] = mapped_column(String(100))
    body_type: Mapped[str | None] = mapped_column(String(50))
    engine_code: Mapped[str | None] = mapped_column(String(50))
    engine_displacement: Mapped[int | None]
    fuel_type: Mapped[str | None] = mapped_column(String(32))
    transmission: Mapped[str | None] = mapped_column(String(32))
    market: Mapped[str | None] = mapped_column(String(50))


class FaultSymptomLink(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "fault_symptom_links"
    __table_args__ = (UniqueConstraint("fault_id", "symptom_code"),)

    fault_id: Mapped[uuid.UUID] = mapped_column(_fault_fk())
    # Code from the safety rule set's symptom catalog.
    symptom_code: Mapped[str] = mapped_column(String(64))
    is_primary: Mapped[bool] = mapped_column(default=False, server_default=false())
    conditions_json: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)


class KnowledgeSource(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "knowledge_sources"
    __table_args__ = (
        enum_check("source_type", SourceType),
        CheckConstraint("length(trim(license_notes)) > 0", name="license_notes_required"),
        CheckConstraint(
            "source_url IS NOT NULL OR document_reference IS NOT NULL",
            name="reference_required",
        ),
        CheckConstraint("accessed_at >= published_at", name="accessed_after_published"),
    )

    fault_id: Mapped[uuid.UUID] = mapped_column(_fault_fk(), index=True)
    source_name: Mapped[str] = mapped_column(String(200))
    source_type: Mapped[str] = mapped_column(String(32))
    source_url: Mapped[str | None] = mapped_column(String(1000))
    document_reference: Mapped[str | None] = mapped_column(String(200))
    published_at: Mapped[date] = mapped_column(Date)
    accessed_at: Mapped[date] = mapped_column(Date)
    license_notes: Mapped[str] = mapped_column(Text)
    usage_scope: Mapped[str] = mapped_column(Text)
    # Expert confirmation that a foreign source applies to the scoped market.
    market_match_verified: Mapped[bool] = mapped_column(default=False, server_default=false())


class KnowledgeReview(UUIDPrimaryKey, Base):
    __tablename__ = "knowledge_reviews"
    __table_args__ = (
        enum_check("decision", ReviewDecision),
        Index("ix_knowledge_reviews_fault_id_revision", "fault_id", "revision"),
    )

    fault_id: Mapped[uuid.UUID] = mapped_column(_fault_fk())
    revision: Mapped[int]
    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(_user_fk(), index=True)
    decision: Mapped[str] = mapped_column(String(32))
    notes: Mapped[str | None] = mapped_column(Text)
    # Digest of the reviewed content; publishing requires the same content.
    content_hash: Mapped[str] = mapped_column(String(64))
    reviewed_at: Mapped[datetime] = mapped_column(default=utcnow, server_default=func.now())


class KnowledgeVersion(UUIDPrimaryKey, Base):
    """Immutable snapshot of one published revision."""

    __tablename__ = "knowledge_versions"
    __table_args__ = (UniqueConstraint("fault_id", "revision"),)

    fault_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fault_knowledge.id", ondelete="RESTRICT")
    )
    revision: Mapped[int]
    content_json: Mapped[dict[str, Any]] = mapped_column(JsonType)
    content_hash: Mapped[str] = mapped_column(String(64))
    review_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("knowledge_reviews.id", ondelete="RESTRICT"), index=True
    )
    approved_by_user_id: Mapped[uuid.UUID] = mapped_column(_user_fk(), index=True)
    approved_at: Mapped[datetime]
    published_by_user_id: Mapped[uuid.UUID] = mapped_column(_user_fk(), index=True)
    published_at: Mapped[datetime] = mapped_column(default=utcnow, server_default=func.now())


class KbRelease(UUIDPrimaryKey, CreatedAt, Base):
    """One change to the live knowledge base; ``kb_version`` identifies the resulting state."""

    __tablename__ = "kb_releases"
    __table_args__ = (
        enum_check("action", ReleaseAction),
        CheckConstraint("sequence >= 1", name="sequence_positive"),
    )

    sequence: Mapped[int] = mapped_column(unique=True)
    kb_version: Mapped[str] = mapped_column(String(32), unique=True)
    action: Mapped[str] = mapped_column(String(16))
    knowledge_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("knowledge_versions.id", ondelete="RESTRICT"), index=True
    )
    released_by_user_id: Mapped[uuid.UUID] = mapped_column(_user_fk(), index=True)
    notes: Mapped[str | None] = mapped_column(Text)


def _reject_change(_: Mapper[Any], __: Connection, target: Base) -> None:
    raise ImmutableRecordError(f"{target.__tablename__} records are immutable")


for _model in (KnowledgeVersion, KbRelease):
    event.listen(_model, "before_update", _reject_change)
    event.listen(_model, "before_delete", _reject_change)
