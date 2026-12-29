"""Appointment requests that reach a service only with explicit consent."""

import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, forbidden, not_found
from app.models import (
    Appointment,
    CaseStatus,
    Consent,
    DiagnosticCase,
    RoleName,
    ServiceBranch,
    User,
    Vehicle,
)
from app.models.base import utcnow
from app.models.enums import AnalyticsEventType, AppointmentStatus, AssignmentStatus
from app.repositories.diagnostic import DiagnosticRepository
from app.repositories.mechanic import MechanicRepository
from app.repositories.resources import ResourceRepository
from app.repositories.service import ACTIVE_APPOINTMENTS, ServiceRepository
from app.schemas.service import (
    AppointmentCreate,
    AppointmentDecision,
    AppointmentDraft,
    AppointmentPreview,
    AppointmentResponse,
    BranchAppointment,
    SharedItem,
)
from app.services.access import ensure_role, get_owned_or_404
from app.services.analytics import AnalyticsRecorder
from app.services.audit import AuditAction, record_audit
from app.services.service_search import day_bounds, is_open_at, service_timezone
from app.triage.rules import RuleSet

SHARE_PURPOSE = "appointment_share"
SHARE_POLICY_VERSION = "appointment-share-v1"


def _items(appointment: Appointment) -> list[SharedItem]:
    return [
        SharedItem.model_validate(item) for item in appointment.shared_data_json.get("items", [])
    ]


class AppointmentService:
    def __init__(self, db: Session, settings: Settings, rules: RuleSet) -> None:
        self._db = db
        self._settings = settings
        self._repo = ServiceRepository(db, allow_synthetic=settings.is_development)
        self._cases = DiagnosticRepository(db)
        self._resources = ResourceRepository(db)
        self._tz = service_timezone(settings)
        self._symptoms = {s.code: s.label for s in rules.symptoms}
        self._lights = {w.code: w.label for w in rules.warning_lights}

    def _vehicle_label(self, vehicle: Vehicle, case: DiagnosticCase) -> str:
        variant = vehicle.variant
        if variant is None:
            label = "Varyantı doğrulanmamış araç"
        else:
            model = variant.model
            parts = [model.make.name, model.name, str(variant.model_year), variant.engine_code]
            label = " ".join(part for part in parts if part)
        mileage = case.mileage_km if case.mileage_km is not None else vehicle.mileage_km
        return label if mileage is None else f"{label} · {mileage} km"

    def _shared(
        self, user: User, case: DiagnosticCase, draft: AppointmentDraft
    ) -> list[SharedItem]:
        items = [SharedItem(field="name", label="Ad soyad", value=user.name)]
        fields = set(draft.share_fields)
        if "vehicle" in fields:
            vehicle = get_owned_or_404(self._resources.get(Vehicle, case.vehicle_id), user)
            items.append(
                SharedItem(field="vehicle", label="Araç", value=self._vehicle_label(vehicle, case))
            )
        if "symptoms" in fields:
            labels = [
                self._symptoms.get(s.symptom_code, s.symptom_code)
                for s in self._cases.symptoms(case.id)
            ]
            labels += [self._lights.get(code, code) for code in case.warning_lights]
            if labels:
                items.append(
                    SharedItem(field="symptoms", label="Belirtiler", value=", ".join(labels))
                )
        if "description" in fields and case.description:
            items.append(SharedItem(field="description", label="Açıklama", value=case.description))
        if "phone" in fields:
            if not user.phone:
                raise AppError("phone_missing", "Hesabınızda kayıtlı telefon numarası yok.", 422)
            items.append(SharedItem(field="phone", label="Telefon", value=user.phone))
        return items

    def _check_slot(self, case: DiagnosticCase, branch: ServiceBranch, when: datetime) -> None:
        now = utcnow()
        if when <= now or when > now + timedelta(days=self._settings.appointment_max_days_ahead):
            raise AppError("invalid_appointment_time", "Randevu zamanı geçersiz.", 422)
        if case.status != CaseStatus.OPEN.value:
            raise AppError("case_closed", "Kapalı vaka için randevu istenemez.", 409)
        local = when.astimezone(self._tz)
        if is_open_at(branch, local) is False:
            raise AppError("branch_closed", "Servis seçilen saatte kapalı.", 409)
        capacity = branch.capacity_per_day or 0
        start, end = day_bounds(local.date(), self._tz)
        if len(self._repo.booked_between(branch.id, start, end)) >= capacity:
            raise AppError("capacity_full", "Bu gün için uygun randevu kalmadı.", 409)
        if self._repo.has_active_appointment(case.id, branch.id):
            raise AppError(
                "appointment_exists", "Bu vaka için bu serviste açık bir randevu var.", 409
            )

    def _preview(
        self, user: User, case: DiagnosticCase, branch: ServiceBranch, draft: AppointmentDraft
    ) -> AppointmentPreview:
        when = draft.requested_at.astimezone(UTC)
        self._check_slot(case, branch, when)
        items = self._shared(user, case, draft)
        payload = {
            "user": str(user.id),
            "case": str(case.id),
            "branch": str(branch.id),
            "branch_name": branch.name,
            "company": branch.company.legal_name,
            "requested_at": when.isoformat(),
            "policy": SHARE_POLICY_VERSION,
            "items": [item.model_dump() for item in items],
        }
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        return AppointmentPreview(
            branch_id=branch.id,
            branch_name=branch.name,
            company_name=branch.company.legal_name,
            requested_at=when,
            items=items,
            policy_version=SHARE_POLICY_VERSION,
            preview_hash=digest,
        )

    def _listed(self, branch_id: uuid.UUID) -> ServiceBranch:
        branch = self._repo.listed_branch(branch_id)
        if branch is None:
            raise not_found()
        return branch

    def preview(self, user: User, draft: AppointmentDraft) -> AppointmentPreview:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        case = get_owned_or_404(self._resources.get(DiagnosticCase, draft.case_id), user)
        return self._preview(user, case, self._listed(draft.branch_id), draft)

    def create(self, user: User, data: AppointmentCreate) -> AppointmentResponse:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        if data.consent_granted is not True:
            raise forbidden(
                "Bilgileriniz servise yalnızca açık onayınızla iletilir.", "consent_required"
            )
        if data.policy_version != SHARE_POLICY_VERSION:
            raise AppError("consent_policy_outdated", "Onay metni güncellendi.", 409)
        case = get_owned_or_404(self._cases.lock(data.case_id), user)
        self._listed(data.branch_id)
        self._repo.lock_branch(data.branch_id)
        branch = self._listed(data.branch_id)
        preview = self._preview(user, case, branch, data)
        if not hmac.compare_digest(
            preview.preview_hash.encode(), (data.preview_hash or "").encode()
        ):
            raise AppError(
                "preview_outdated", "Paylaşılacak bilgiler değişti. Lütfen yeniden inceleyin.", 409
            )
        consent = Consent(
            id=uuid.uuid4(),
            user_id=user.id,
            purpose=SHARE_PURPOSE,
            policy_version=SHARE_POLICY_VERSION,
        )
        self._repo.add(consent)
        self._db.flush()
        appointment = Appointment(
            id=uuid.uuid4(),
            case_id=case.id,
            branch_id=branch.id,
            branch=branch,
            user_id=user.id,
            consent_id=consent.id,
            requested_at=preview.requested_at,
            status=AppointmentStatus.REQUESTED.value,
            shared_data_json={"items": [item.model_dump() for item in preview.items]},
        )
        self._repo.add(appointment)
        record_audit(
            self._db,
            AuditAction.APPOINTMENT_REQUESTED,
            actor_user_id=user.id,
            entity_type="appointment",
            entity_id=appointment.id,
            metadata={
                "branch_id": str(branch.id),
                "consent_id": str(consent.id),
                "shared_fields": [item.field for item in preview.items],
            },
        )
        AnalyticsRecorder(self._db).record(
            user.id, case.id, AnalyticsEventType.APPOINTMENT_REQUESTED
        )
        self._db.commit()
        return self._view(appointment)

    def _close_assignment(self, appointment: Appointment) -> None:
        assignment = MechanicRepository(self._db).open_for_appointment(appointment.id)
        if assignment is not None:
            assignment.status = AssignmentStatus.CANCELLED.value

    def _consent_active(self, appointment: Appointment) -> bool:
        consent = self._repo.consent(appointment.consent_id)
        return (
            consent is not None
            and consent.withdrawn_at is None
            and consent.user_id == appointment.user_id
            and consent.purpose == SHARE_PURPOSE
        )

    def _view(self, appointment: Appointment) -> AppointmentResponse:
        active = self._consent_active(appointment)
        return AppointmentResponse(
            id=appointment.id,
            case_id=appointment.case_id,
            branch_id=appointment.branch_id,
            branch_name=appointment.branch.name,
            requested_at=appointment.requested_at,
            confirmed_at=appointment.confirmed_at,
            status=AppointmentStatus(appointment.status),
            consent_active=active,
            shared_items=_items(appointment) if active else [],
            created_at=appointment.created_at,
        )

    def list_own(
        self, user: User, limit: int, offset: int
    ) -> tuple[list[AppointmentResponse], int]:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        rows, total = self._repo.user_appointments(user.id, limit, offset)
        return [self._view(row) for row in rows], total

    def read(self, user: User, appointment: Appointment) -> AppointmentResponse:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        return self._view(get_owned_or_404(appointment, user))

    def cancel(self, user: User, appointment: Appointment) -> AppointmentResponse:
        """Cancel the request and withdraw the sharing consent."""
        ensure_role(user, RoleName.VEHICLE_OWNER)
        get_owned_or_404(appointment, user)
        self._repo.lock_branch(appointment.branch_id)
        self._db.refresh(appointment)
        consent = self._repo.consent(appointment.consent_id)
        if consent is not None and consent.withdrawn_at is None:
            consent.withdrawn_at = max(utcnow(), consent.granted_at)
            appointment.shared_data_json = {"items": []}
            if appointment.status in ACTIVE_APPOINTMENTS:
                appointment.status = AppointmentStatus.CANCELLED.value
            self._close_assignment(appointment)
            record_audit(
                self._db,
                AuditAction.APPOINTMENT_CANCELLED,
                actor_user_id=user.id,
                entity_type="appointment",
                entity_id=appointment.id,
                metadata={"consent_id": str(consent.id)},
            )
        self._db.commit()
        return self._view(appointment)

    # Service side

    @staticmethod
    def _branch_view(appointment: Appointment) -> BranchAppointment:
        return BranchAppointment(
            id=appointment.id,
            branch_id=appointment.branch_id,
            requested_at=appointment.requested_at,
            confirmed_at=appointment.confirmed_at,
            status=AppointmentStatus(appointment.status),
            shared_items=_items(appointment),
            created_at=appointment.created_at,
        )

    def for_branch(
        self, user: User, branch: ServiceBranch, limit: int, offset: int
    ) -> tuple[list[BranchAppointment], int]:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        get_owned_or_404(branch, user)
        rows, total = self._repo.branch_appointments(branch.id, limit, offset)
        return [self._branch_view(row) for row in rows if self._consent_active(row)], total

    def decide(
        self,
        user: User,
        branch: ServiceBranch,
        appointment_id: uuid.UUID,
        data: AppointmentDecision,
    ) -> BranchAppointment:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        get_owned_or_404(branch, user)
        branch = get_owned_or_404(self._repo.lock_branch(branch.id), user)
        appointment = self._repo.appointment(appointment_id)
        if appointment is None or appointment.branch_id != branch.id:
            raise not_found()
        self._db.refresh(appointment)
        if not self._consent_active(appointment):
            raise not_found()
        if appointment.status != AppointmentStatus.REQUESTED.value:
            raise AppError("invalid_transition", "Bu talep zaten sonuçlanmış.", 409)
        if data.decision == "confirm":
            self._listed(branch.id)
            appointment.status = AppointmentStatus.CONFIRMED.value
            appointment.confirmed_at = utcnow()
        else:
            appointment.status = AppointmentStatus.REJECTED.value
            self._close_assignment(appointment)
        record_audit(
            self._db,
            AuditAction.APPOINTMENT_DECIDED,
            actor_user_id=user.id,
            entity_type="appointment",
            entity_id=appointment.id,
            metadata={"status": appointment.status},
        )
        AnalyticsRecorder(self._db).appointment_decided(appointment)
        self._db.commit()
        return self._branch_view(appointment)
