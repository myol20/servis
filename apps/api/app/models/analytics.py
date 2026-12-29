import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPrimaryKey, enum_check
from app.models.enums import AnalyticsEventType

# Allowed ``value`` range per event type; ``None`` means the event carries no value.
VALUE_RANGES: dict[AnalyticsEventType, tuple[int, int] | None] = {
    AnalyticsEventType.CASE_CREATED: None,
    AnalyticsEventType.APPOINTMENT_REQUESTED: None,
    AnalyticsEventType.APPOINTMENT_CONFIRMED: (0, 2_147_483_647),
    AnalyticsEventType.APPOINTMENT_REJECTED: (0, 2_147_483_647),
    AnalyticsEventType.REPAIR_OUTCOME: (0, 1),
    AnalyticsEventType.TOP3_RESULT: (0, 1),
    AnalyticsEventType.SATISFACTION: (1, 5),
    AnalyticsEventType.ROUTING_REVIEW: (0, 1),
    AnalyticsEventType.TRIAGE_REVIEW: (0, 1),
}


def value_check_sql() -> str:
    clauses = []
    for kind, bounds in VALUE_RANGES.items():
        rule = (
            "value IS NULL"
            if bounds is None
            else f"value IS NOT NULL AND value BETWEEN {bounds[0]} AND {bounds[1]}"
        )
        clauses.append(f"(event_type = '{kind.value}' AND {rule})")
    return " OR ".join(clauses)


class AnalyticsSubject(UUIDPrimaryKey, CreatedAt, Base):
    """Links an active analytics consent to its pseudonym; removed on withdrawal."""

    __tablename__ = "analytics_subjects"

    consent_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consents.id", ondelete="CASCADE"), unique=True
    )
    subject_ref: Mapped[str] = mapped_column(String(48), unique=True)
    # Random per-consent key used to derive pseudonyms.
    pseudonym_key: Mapped[bytes] = mapped_column(LargeBinary)


class AnalyticsEvent(UUIDPrimaryKey, CreatedAt, Base):
    """Pseudonymous pilot event; holds no identifiers, free text or location."""

    __tablename__ = "analytics_events"
    __table_args__ = (
        enum_check("event_type", AnalyticsEventType),
        CheckConstraint(value_check_sql(), name="value_range"),
        CheckConstraint("length(subject_ref) = 40", name="subject_ref_length"),
        CheckConstraint("length(case_ref) = 37", name="case_ref_length"),
        Index("ix_analytics_events_event_type_created_at", "event_type", "created_at"),
    )

    subject_ref: Mapped[str] = mapped_column(String(48), index=True)
    case_ref: Mapped[str] = mapped_column(String(48), index=True)
    event_type: Mapped[str] = mapped_column(String(32))
    value: Mapped[int | None]
