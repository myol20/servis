import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, JsonType, UUIDPrimaryKey, enum_check, utcnow
from app.models.enums import AssignmentStatus, MechanicDocumentType, MessageKind, ShareScope


class MechanicDocument(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "mechanic_documents"
    __table_args__ = (
        enum_check("document_type", MechanicDocumentType),
        CheckConstraint("size_bytes > 0", name="size_bytes_positive"),
    )

    mechanic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mechanics.id", ondelete="CASCADE"), index=True
    )
    document_type: Mapped[str] = mapped_column(String(32))
    storage_key: Mapped[str] = mapped_column(String(128), unique=True)
    media_type: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int]


class CaseAssignment(UUIDPrimaryKey, Base):
    __tablename__ = "case_assignments"
    __table_args__ = (
        enum_check("status", AssignmentStatus),
        Index("ix_case_assignments_mechanic_id_assigned_at", "mechanic_id", "assigned_at"),
        Index("ix_case_assignments_branch_id_assigned_at", "branch_id", "assigned_at"),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_cases.id", ondelete="CASCADE"), index=True
    )
    mechanic_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("mechanics.id", ondelete="CASCADE"))
    branch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_branches.id", ondelete="CASCADE")
    )
    appointment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("appointments.id", ondelete="CASCADE"), index=True
    )
    assigned_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(
        String(16),
        default=AssignmentStatus.OFFERED.value,
        server_default=AssignmentStatus.OFFERED.value,
    )
    assigned_at: Mapped[datetime] = mapped_column(default=utcnow, server_default=func.now())
    # When the mechanic accepted or declined.
    responded_at: Mapped[datetime | None]
    updated_at: Mapped[datetime] = mapped_column(
        default=utcnow, onupdate=utcnow, server_default=func.now()
    )


class CaseShare(UUIDPrimaryKey, CreatedAt, Base):
    """One grant of a sharing scope; active while its consent is not withdrawn."""

    __tablename__ = "case_shares"
    __table_args__ = (
        enum_check("scope", ShareScope),
        Index("ix_case_shares_assignment_id_scope", "assignment_id", "scope"),
    )

    assignment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("case_assignments.id", ondelete="CASCADE")
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_cases.id", ondelete="CASCADE"), index=True
    )
    scope: Mapped[str] = mapped_column(String(16))
    consent_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consents.id", ondelete="CASCADE"), unique=True
    )


class CaseMessage(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "case_messages"
    __table_args__ = (
        enum_check("kind", MessageKind),
        Index("ix_case_messages_assignment_id_created_at", "assignment_id", "created_at"),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_cases.id", ondelete="CASCADE"), index=True
    )
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("case_assignments.id", ondelete="CASCADE")
    )
    sender_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(
        String(16), default=MessageKind.MESSAGE.value, server_default=MessageKind.MESSAGE.value
    )
    # HTML-escaped text.
    body: Mapped[str] = mapped_column(Text)


class RepairOutcome(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "repair_outcomes"
    __table_args__ = (
        CheckConstraint(
            "(customer_confirmed AND customer_confirmed_at IS NOT NULL) "
            "OR (NOT customer_confirmed AND customer_confirmed_at IS NULL)",
            name="confirmation_consistent",
        ),
        CheckConstraint(
            "NOT (customer_confirmed AND customer_disputed_at IS NOT NULL)",
            name="single_customer_decision",
        ),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_cases.id", ondelete="CASCADE"), index=True
    )
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("case_assignments.id", ondelete="CASCADE"), unique=True
    )
    mechanic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mechanics.id", ondelete="CASCADE"), index=True
    )
    confirmed_fault_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("fault_knowledge.id", ondelete="RESTRICT"), index=True
    )
    # Published title at the time the outcome was recorded.
    confirmed_fault_title: Mapped[str | None] = mapped_column(String(200))
    # HTML-escaped text fields.
    diagnosis_summary: Mapped[str] = mapped_column(Text)
    work_summary: Mapped[str] = mapped_column(Text)
    parts_json: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, default=list)
    resolved: Mapped[bool] = mapped_column(default=False, server_default=false())
    customer_confirmed: Mapped[bool] = mapped_column(default=False, server_default=false())
    customer_confirmed_at: Mapped[datetime | None]
    customer_disputed_at: Mapped[datetime | None]
