import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, JsonType, UUIDPrimaryKey, enum_check, utcnow
from app.models.enums import CaseStatus, ConfidenceBand, ConsentStatus
from app.triage.rules import SymptomSeverity, TriageLevel


class DiagnosticCase(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "diagnostic_cases"
    __table_args__ = (
        CheckConstraint("mileage_km IS NULL OR mileage_km >= 0", name="mileage_km_non_negative"),
        enum_check("status", CaseStatus),
        enum_check("severity", TriageLevel),
        Index("ix_diagnostic_cases_owner_user_id_created_at", "owner_user_id", "created_at"),
    )

    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), index=True
    )
    owner_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    description: Mapped[str | None] = mapped_column(Text)
    mileage_km: Mapped[int | None]
    warning_lights: Mapped[list[str]] = mapped_column(JsonType, default=list)
    # Answers to triage follow-up questions: question id -> option id.
    triage_answers: Mapped[dict[str, str]] = mapped_column(JsonType, default=dict)
    status: Mapped[str] = mapped_column(
        String(16), default=CaseStatus.OPEN.value, server_default=CaseStatus.OPEN.value
    )
    # Latest triage level.
    severity: Mapped[str] = mapped_column(String(16))
    updated_at: Mapped[datetime] = mapped_column(
        default=utcnow, onupdate=utcnow, server_default=func.now()
    )


class CaseSymptom(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "case_symptoms"
    __table_args__ = (
        UniqueConstraint("case_id", "symptom_code"),
        enum_check("severity", SymptomSeverity),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_cases.id", ondelete="CASCADE")
    )
    # Code from the safety rule set's symptom catalog.
    symptom_code: Mapped[str] = mapped_column(String(64))
    severity: Mapped[str] = mapped_column(String(16))
    conditions_json: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)


class CaseAttachment(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "case_attachments"
    __table_args__ = (
        enum_check("consent_status", ConsentStatus),
        CheckConstraint("size_bytes > 0", name="size_bytes_positive"),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_cases.id", ondelete="CASCADE"), index=True
    )
    storage_key: Mapped[str] = mapped_column(String(128), unique=True)
    media_type: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int]
    consent_status: Mapped[str] = mapped_column(
        String(16), default=ConsentStatus.PENDING.value, server_default=ConsentStatus.PENDING.value
    )
    consent_updated_at: Mapped[datetime | None]


class TriageRecord(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "triage_results"
    __table_args__ = (
        enum_check("level", TriageLevel),
        Index("ix_triage_results_case_id_created_at", "case_id", "created_at"),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_cases.id", ondelete="CASCADE")
    )
    level: Mapped[str] = mapped_column(String(16))
    matched_rule_ids: Mapped[list[str]] = mapped_column(JsonType, default=list)
    rules_version: Mapped[str] = mapped_column(String(32))
    # Rendered messages and follow-up questions as shown to the user.
    result_json: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)


class DiagnosticSuggestion(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "diagnostic_suggestions"
    __table_args__ = (
        enum_check("confidence_band", ConfidenceBand),
        CheckConstraint("rank >= 1", name="rank_positive"),
        UniqueConstraint("evaluation_id", "rank"),
        Index("ix_diagnostic_suggestions_case_id_created_at", "case_id", "created_at"),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_cases.id", ondelete="CASCADE")
    )
    # Groups the suggestions produced by one evaluation.
    evaluation_id: Mapped[uuid.UUID]
    fault_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fault_knowledge.id", ondelete="RESTRICT"), index=True
    )
    knowledge_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("knowledge_versions.id", ondelete="RESTRICT"), index=True
    )
    rank: Mapped[int]
    confidence_band: Mapped[str] = mapped_column(String(16))
    explanation: Mapped[str] = mapped_column(Text)
    why_matched: Mapped[list[dict[str, str]]] = mapped_column(JsonType, default=list)
    engine_version: Mapped[str] = mapped_column(String(64))
    kb_version: Mapped[str] = mapped_column(String(32))
