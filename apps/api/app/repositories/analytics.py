import uuid
from datetime import datetime

from sqlalchemy import ColumnElement, Select, delete, func, select

from app.models import (
    AnalyticsEvent,
    AnalyticsSubject,
    Consent,
    DiagnosticCase,
    DiagnosticSuggestion,
    User,
    UserStatus,
)
from app.models.enums import AnalyticsEventType, ConsentPurpose
from app.repositories.vehicle import _Repository

ANALYTICS_PURPOSE = ConsentPurpose.ANALYTICS.value
ANALYTICS_POLICY_VERSION = "analytics-v1"


def _window(start: datetime | None, end: datetime | None) -> list[ColumnElement[bool]]:
    # Only events of subjects whose consent is still in force are counted.
    active = (
        select(AnalyticsSubject.subject_ref)
        .join(Consent, Consent.id == AnalyticsSubject.consent_id)
        .join(User, User.id == Consent.user_id)
        .where(
            Consent.purpose == ANALYTICS_PURPOSE,
            Consent.policy_version == ANALYTICS_POLICY_VERSION,
            Consent.withdrawn_at.is_(None),
            User.status == UserStatus.ACTIVE.value,
        )
    )
    clauses: list[ColumnElement[bool]] = [AnalyticsEvent.subject_ref.in_(active)]
    if start is not None:
        clauses.append(AnalyticsEvent.created_at >= start)
    if end is not None:
        clauses.append(AnalyticsEvent.created_at < end)
    return clauses


class AnalyticsRepository(_Repository):
    def lock_user(self, user_id: uuid.UUID) -> User | None:
        return self._db.scalar(
            select(User)
            .where(User.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    def consents(self, user_id: uuid.UUID) -> list[Consent]:
        return list(
            self._db.scalars(
                select(Consent)
                .where(Consent.user_id == user_id, Consent.purpose == ANALYTICS_PURPOSE)
                .order_by(Consent.granted_at.desc(), Consent.withdrawn_at.is_(None), Consent.id)
                .execution_options(populate_existing=True)
            )
        )

    def active_consent(self, user_id: uuid.UUID) -> Consent | None:
        """The consent in force; the most recent decision wins."""
        rows = self.consents(user_id)
        if not rows:
            return None
        latest = rows[0]
        if latest.withdrawn_at is not None or latest.policy_version != ANALYTICS_POLICY_VERSION:
            return None
        owner = self._db.get(User, user_id)
        if owner is None or owner.status != UserStatus.ACTIVE.value or owner.deleted_at:
            return None
        return latest

    def subject(self, consent_id: uuid.UUID) -> AnalyticsSubject | None:
        return self._db.scalar(
            select(AnalyticsSubject).where(AnalyticsSubject.consent_id == consent_id)
        )

    def subjects_of(self, user_id: uuid.UUID) -> list[AnalyticsSubject]:
        consents = select(Consent.id).where(
            Consent.user_id == user_id, Consent.purpose == ANALYTICS_PURPOSE
        )
        return list(
            self._db.scalars(
                select(AnalyticsSubject).where(AnalyticsSubject.consent_id.in_(consents))
            )
        )

    def erase_subject(self, subject: AnalyticsSubject) -> None:
        self._db.execute(
            delete(AnalyticsEvent)
            .where(AnalyticsEvent.subject_ref == subject.subject_ref)
            .execution_options(synchronize_session=False)
        )
        self._db.delete(subject)

    def erase_cases(self, case_refs: list[str]) -> None:
        if case_refs:
            self._db.execute(
                delete(AnalyticsEvent)
                .where(AnalyticsEvent.case_ref.in_(case_refs))
                .execution_options(synchronize_session=False)
            )

    def vehicle_case_ids(self, vehicle_id: uuid.UUID) -> list[uuid.UUID]:
        return list(
            self._db.scalars(
                select(DiagnosticCase.id).where(DiagnosticCase.vehicle_id == vehicle_id)
            )
        )

    def has_event(self, case_ref: str, kind: AnalyticsEventType) -> bool:
        found = self._db.scalar(
            select(AnalyticsEvent.id)
            .where(AnalyticsEvent.case_ref == case_ref, AnalyticsEvent.event_type == kind.value)
            .limit(1)
        )
        return found is not None

    def suggestions_before(
        self, case_id: uuid.UUID, moment: datetime
    ) -> list[DiagnosticSuggestion]:
        evaluation_id = self._db.scalar(
            select(DiagnosticSuggestion.evaluation_id)
            .where(
                DiagnosticSuggestion.case_id == case_id, DiagnosticSuggestion.created_at <= moment
            )
            .order_by(DiagnosticSuggestion.created_at.desc(), DiagnosticSuggestion.evaluation_id)
            .limit(1)
        )
        if evaluation_id is None:
            return []
        return list(
            self._db.scalars(
                select(DiagnosticSuggestion)
                .where(
                    DiagnosticSuggestion.case_id == case_id,
                    DiagnosticSuggestion.evaluation_id == evaluation_id,
                )
                .order_by(DiagnosticSuggestion.rank)
            )
        )

    # KPI queries

    def totals(self, start: datetime | None, end: datetime | None) -> tuple[int, int]:
        events, subjects = self._db.execute(
            select(
                func.count(AnalyticsEvent.id), func.count(AnalyticsEvent.subject_ref.distinct())
            ).where(*_window(start, end))
        ).one()
        return int(events), int(subjects)

    def values(
        self, kinds: tuple[AnalyticsEventType, ...], start: datetime | None, end: datetime | None
    ) -> list[int]:
        rows = self._db.scalars(
            select(AnalyticsEvent.value).where(
                AnalyticsEvent.event_type.in_([kind.value for kind in kinds]),
                *_window(start, end),
            )
        )
        return [value for value in rows if value is not None]

    def conversion(self, start: datetime | None, end: datetime | None) -> tuple[int, int]:
        """Cases created in the window and how many of them got a confirmed appointment."""
        cohort: Select[str] = select(AnalyticsEvent.case_ref).where(
            AnalyticsEvent.event_type == AnalyticsEventType.CASE_CREATED.value,
            *_window(start, end),
        )
        created = self._db.scalar(select(func.count()).select_from(cohort.distinct().subquery()))
        confirmed = self._db.scalar(
            select(func.count(AnalyticsEvent.case_ref.distinct())).where(
                AnalyticsEvent.event_type == AnalyticsEventType.APPOINTMENT_CONFIRMED.value,
                AnalyticsEvent.case_ref.in_(cohort),
                *_window(None, end),
            )
        )
        return int(confirmed or 0), int(created or 0)
