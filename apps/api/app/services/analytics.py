"""Consent-gated pilot analytics and KPI calculation."""

import hashlib
import hmac
import secrets
import uuid
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from statistics import fmean, median
from typing import Literal

from sqlalchemy.orm import Session

from app.core.errors import AppError, forbidden, not_found
from app.ml.privacy import letters
from app.models import (
    AnalyticsEvent,
    AnalyticsSubject,
    Appointment,
    Consent,
    DiagnosticCase,
    RepairOutcome,
    RoleName,
    User,
)
from app.models.analytics import VALUE_RANGES
from app.models.base import utcnow
from app.models.enums import AnalyticsEventType as Event
from app.models.enums import AppointmentStatus
from app.repositories.analytics import (
    ANALYTICS_POLICY_VERSION,
    ANALYTICS_PURPOSE,
    AnalyticsRepository,
)
from app.repositories.diagnostic import DiagnosticRepository
from app.schemas.analytics import (
    AnalyticsConsent,
    Kpi,
    KpiKey,
    PilotDashboard,
    PilotReviewInput,
)
from app.services.access import ensure_role, get_owned_or_404
from app.services.audit import AuditAction, record_audit

TOP_N = 3
MAX_DURATION = 2_147_483_647


def pseudonym(key: bytes, kind: str, value: uuid.UUID | str) -> str:
    digest = hmac.new(key, f"{kind}:{value}".encode(), hashlib.sha256).hexdigest()
    return f"{kind}_{letters(digest[:32])}"


def _check_value(kind: Event, value: int | None) -> None:
    bounds = VALUE_RANGES[kind]
    if bounds is None:
        if value is not None:
            raise ValueError(f"{kind.value} carries no value")
        return
    if type(value) is not int or not bounds[0] <= value <= bounds[1]:
        raise ValueError(f"{kind.value} value is out of range")


class AnalyticsRecorder:
    """Adds events to the caller's transaction, only for owners with analytics consent."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._repo = AnalyticsRepository(db)

    def subject_for(self, owner_id: uuid.UUID) -> AnalyticsSubject | None:
        consent = self._repo.active_consent(owner_id)
        return None if consent is None else self._repo.subject(consent.id)

    def record(
        self, owner_id: uuid.UUID, case_id: uuid.UUID, kind: Event, value: int | None = None
    ) -> AnalyticsEvent | None:
        kind = Event(kind)
        _check_value(kind, value)
        subject = self.subject_for(owner_id)
        if subject is None:
            return None
        event = AnalyticsEvent(
            id=uuid.uuid4(),
            subject_ref=subject.subject_ref,
            case_ref=pseudonym(subject.pseudonym_key, "case", case_id),
            event_type=kind.value,
            value=value,
            created_at=utcnow(),
        )
        self._repo.add(event)
        return event

    def appointment_decided(self, appointment: Appointment) -> None:
        kind = (
            Event.APPOINTMENT_CONFIRMED
            if appointment.status == AppointmentStatus.CONFIRMED.value
            else Event.APPOINTMENT_REJECTED
        )
        elapsed = int((utcnow() - appointment.created_at).total_seconds())
        self.record(
            appointment.user_id, appointment.case_id, kind, min(max(elapsed, 0), MAX_DURATION)
        )

    def outcome_decided(self, case: DiagnosticCase, outcome: RepairOutcome) -> None:
        confirmed = outcome.customer_confirmed
        resolved = int(confirmed and outcome.resolved)
        if self.record(case.owner_user_id, case.id, Event.REPAIR_OUTCOME, resolved) is None:
            return
        if not confirmed or outcome.confirmed_fault_id is None:
            return
        suggestions = self._repo.suggestions_before(case.id, outcome.created_at)
        if not suggestions:
            return
        hit = any(
            row.rank <= TOP_N and row.fault_id == outcome.confirmed_fault_id for row in suggestions
        )
        self.record(case.owner_user_id, case.id, Event.TOP3_RESULT, int(hit))

    def forget_cases(self, owner_id: uuid.UUID, case_ids: Iterable[uuid.UUID]) -> None:
        ids = list(case_ids)
        for subject in self._repo.subjects_of(owner_id):
            self._repo.erase_cases(
                [pseudonym(subject.pseudonym_key, "case", case_id) for case_id in ids]
            )

    def forget_vehicle(self, owner_id: uuid.UUID, vehicle_id: uuid.UUID) -> None:
        if self._repo.subjects_of(owner_id):
            self.forget_cases(owner_id, self._repo.vehicle_case_ids(vehicle_id))


def _ratio(key: KpiKey, label: str, numerator: int, sample: int) -> Kpi:
    return Kpi(
        key=key,
        label=label,
        unit="ratio",
        value=numerator / sample if sample else None,
        numerator=numerator,
        sample_size=sample,
        target=None,
    )


def _utc(moment: datetime | None) -> datetime | None:
    if moment is None:
        return None
    if moment.tzinfo is None:
        raise AppError("invalid_period", "Tarihler saat dilimi içermelidir.", 422)
    return moment.astimezone(UTC)


class AnalyticsService:
    def __init__(self, db: Session) -> None:
        self._db = db
        self._repo = AnalyticsRepository(db)
        self._cases = DiagnosticRepository(db)
        self._recorder = AnalyticsRecorder(db)

    def _audit(self, user: User, action: AuditAction, entity: str, entity_id: uuid.UUID) -> None:
        record_audit(
            self._db, action, actor_user_id=user.id, entity_type=entity, entity_id=entity_id
        )

    # Consent

    def consent(self, user: User) -> AnalyticsConsent:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        consent = self._repo.active_consent(user.id)
        return AnalyticsConsent(
            purpose="analytics",
            granted=consent is not None,
            granted_at=consent.granted_at if consent is not None else None,
            policy_version=ANALYTICS_POLICY_VERSION,
        )

    def _withdraw_all(self, user: User) -> None:
        now = utcnow()
        for subject in self._repo.subjects_of(user.id):
            self._repo.erase_subject(subject)
        for consent in self._repo.consents(user.id):
            if consent.withdrawn_at is None:
                consent.withdrawn_at = max(now, consent.granted_at)
                self._audit(user, AuditAction.ANALYTICS_CONSENT_WITHDRAWN, "consent", consent.id)
        self._db.flush()

    def grant(self, user: User, granted: bool, policy_version: str) -> AnalyticsConsent:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        if granted is not True:
            raise forbidden("Analitik izni açıkça verilmelidir.", "analytics_consent_required")
        if policy_version != ANALYTICS_POLICY_VERSION:
            raise AppError("consent_policy_outdated", "İzin metni güncellendi.", 409)
        self._repo.lock_user(user.id)
        if self._repo.active_consent(user.id) is None:
            previous = self._repo.consents(user.id)
            self._withdraw_all(user)
            granted_at = utcnow()
            if previous and granted_at <= previous[0].granted_at:
                granted_at = previous[0].granted_at + timedelta(microseconds=1)
            consent = Consent(
                id=uuid.uuid4(),
                user_id=user.id,
                purpose=ANALYTICS_PURPOSE,
                policy_version=ANALYTICS_POLICY_VERSION,
                granted_at=granted_at,
            )
            self._repo.add(consent)
            self._db.flush()
            key = secrets.token_bytes(32)
            self._repo.add(
                AnalyticsSubject(
                    id=uuid.uuid4(),
                    consent_id=consent.id,
                    subject_ref=pseudonym(key, "subject", user.id),
                    pseudonym_key=key,
                )
            )
            self._audit(user, AuditAction.ANALYTICS_CONSENT_GRANTED, "consent", consent.id)
        self._db.commit()
        return self.consent(user)

    def withdraw(self, user: User) -> None:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        self._repo.lock_user(user.id)
        self._withdraw_all(user)
        self._db.commit()

    # Manual inputs

    def _record_once(self, case: DiagnosticCase, kind: Event, value: int) -> None:
        subject = self._recorder.subject_for(case.owner_user_id)
        if subject is None:
            raise AppError("analytics_consent_required", "Analitik izni kapalı.", 409)
        case_ref = pseudonym(subject.pseudonym_key, "case", case.id)
        if self._repo.has_event(case_ref, kind):
            raise AppError("already_recorded", "Bu vaka için kayıt zaten var.", 409)
        self._recorder.record(case.owner_user_id, case.id, kind, value)

    def satisfaction(self, user: User, case: DiagnosticCase, score: int) -> None:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        get_owned_or_404(case, user)
        case = get_owned_or_404(self._cases.lock(case.id), user)
        self._record_once(case, Event.SATISFACTION, score)
        self._db.commit()

    def review(self, user: User, case_id: uuid.UUID, data: PilotReviewInput) -> None:
        ensure_role(user, RoleName.PLATFORM_ADMIN, RoleName.TECHNICAL_EDITOR)
        case = self._cases.lock(case_id)
        if case is None or case.owner_user_id == user.id:
            raise not_found()
        kind = Event.ROUTING_REVIEW if data.kind == "routing" else Event.TRIAGE_REVIEW
        self._record_once(case, kind, int(data.failed))
        record_audit(
            self._db,
            AuditAction.PILOT_REVIEW_RECORDED,
            actor_user_id=user.id,
            entity_type="diagnostic_case",
            entity_id=case.id,
            metadata={"kind": data.kind},
        )
        self._db.commit()

    # KPIs

    def dashboard(
        self, user: User, start: datetime | None = None, end: datetime | None = None
    ) -> PilotDashboard:
        ensure_role(user, RoleName.PLATFORM_ADMIN)
        start, end = _utc(start), _utc(end)
        if start is not None and end is not None and start >= end:
            raise AppError("invalid_period", "Başlangıç bitişten önce olmalıdır.", 422)

        def values(*kinds: Event) -> list[int]:
            return self._repo.values(kinds, start, end)

        def share(key: KpiKey, label: str, kind: Event) -> Kpi:
            rows = values(kind)
            return _ratio(key, label, sum(rows), len(rows))

        def summary(
            key: KpiKey,
            label: str,
            unit: Literal["seconds", "score"],
            rows: list[int],
            value: float | None,
        ) -> Kpi:
            return Kpi(
                key=key,
                label=label,
                unit=unit,
                value=value,
                numerator=None,
                sample_size=len(rows),
                target=None,
            )

        triage = values(Event.TRIAGE_REVIEW)
        durations = values(Event.APPOINTMENT_CONFIRMED, Event.APPOINTMENT_REJECTED)
        scores = values(Event.SATISFACTION)
        converted, created = self._repo.conversion(start, end)
        events, participants = self._repo.totals(start, end)
        return PilotDashboard(
            generated_at=utcnow(),
            start=start,
            end=end,
            event_count=events,
            participant_count=participants,
            kpis=[
                share("misrouting_rate", "Yanlış yönlendirme oranı", Event.ROUTING_REVIEW),
                Kpi(
                    key="triage_misses",
                    label="Güvenlik triyajı kaçırma",
                    unit="count",
                    value=float(sum(triage)) if triage else None,
                    numerator=sum(triage),
                    sample_size=len(triage),
                    target=0,
                ),
                summary(
                    "service_response_time",
                    "Servis dönüş süresi (medyan)",
                    "seconds",
                    durations,
                    float(median(durations)) if durations else None,
                ),
                _ratio("appointment_conversion", "Randevu dönüşümü", converted, created),
                share("resolution_rate", "Çözüm oranı", Event.REPAIR_OUTCOME),
                summary(
                    "satisfaction",
                    "Kullanıcı memnuniyeti",
                    "score",
                    scores,
                    fmean(scores) if scores else None,
                ),
                share("top3_hit_rate", "Top-3 isabet", Event.TOP3_RESULT),
            ],
        )
