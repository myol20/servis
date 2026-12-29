import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPrimaryKey, enum_check, utcnow
from app.models.enums import (
    FeedbackAuthor,
    FeedbackVerdict,
    LabelerKind,
    LabelStatus,
    VerificationMethod,
)


class SuggestionFeedback(UUIDPrimaryKey, CreatedAt, Base):
    """Structured opinion on one suggestion; never a training label on its own."""

    __tablename__ = "suggestion_feedback"
    __table_args__ = (
        enum_check("author_kind", FeedbackAuthor),
        enum_check("verdict", FeedbackVerdict),
        UniqueConstraint("suggestion_id", "author_user_id"),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_cases.id", ondelete="CASCADE"), index=True
    )
    suggestion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_suggestions.id", ondelete="CASCADE")
    )
    author_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    author_kind: Mapped[str] = mapped_column(String(16))
    verdict: Mapped[str] = mapped_column(String(16))
    updated_at: Mapped[datetime] = mapped_column(
        default=utcnow, onupdate=utcnow, server_default=func.now()
    )


class LabelRecord(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "label_records"
    __table_args__ = (
        enum_check("label_status", LabelStatus),
        enum_check("labeler_kind", LabelerKind),
        enum_check("verification_method", VerificationMethod),
        CheckConstraint(
            "label_status <> 'verified' OR (reviewed_by_user_id IS NOT NULL "
            "AND reviewed_at IS NOT NULL AND reviewed_by_user_id <> labeled_by_user_id)",
            name="verified_needs_independent_review",
        ),
        CheckConstraint(
            "(reviewed_by_user_id IS NULL AND reviewed_at IS NULL) "
            "OR (reviewed_by_user_id IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="review_consistent",
        ),
        Index("ix_label_records_label_status_created_at", "label_status", "created_at"),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_cases.id", ondelete="CASCADE"), index=True
    )
    repair_outcome_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("repair_outcomes.id", ondelete="CASCADE"), index=True
    )
    confirmed_fault_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fault_knowledge.id", ondelete="RESTRICT"), index=True
    )
    # Published snapshot the label was attached to.
    knowledge_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("knowledge_versions.id", ondelete="RESTRICT"), index=True
    )
    labeled_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    labeler_kind: Mapped[str] = mapped_column(String(16))
    verification_method: Mapped[str] = mapped_column(String(32))
    label_status: Mapped[str] = mapped_column(
        String(16), default=LabelStatus.PROPOSED.value, server_default=LabelStatus.PROPOSED.value
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    reviewed_at: Mapped[datetime | None]
    updated_at: Mapped[datetime] = mapped_column(
        default=utcnow, onupdate=utcnow, server_default=func.now()
    )
