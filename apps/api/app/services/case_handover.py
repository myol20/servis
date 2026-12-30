"""Case assignment, sharing consent, messaging and repair outcomes."""

import html
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, forbidden, not_found
from app.core.rate_limit import Limit, RateLimiter
from app.models import (
    CaseAssignment,
    CaseMessage,
    CaseShare,
    CaseStatus,
    Consent,
    ConsentStatus,
    DiagnosticCase,
    KnowledgeVersion,
    RepairOutcome,
    RoleName,
    ServiceBranch,
    User,
    Vehicle,
    VerificationStatus,
)
from app.models.base import utcnow
from app.models.enums import AppointmentStatus, AssignmentStatus, MessageKind, ShareScope
from app.repositories.diagnostic import DiagnosticRepository
from app.repositories.feedback import FeedbackRepository
from app.repositories.knowledge import KnowledgeRepository
from app.repositories.mechanic import OPEN_ASSIGNMENTS, MechanicRepository, share_purpose
from app.repositories.resources import ResourceRepository
from app.repositories.service import ServiceRepository
from app.schemas.diagnostic import AttachmentResponse, DownloadUrlResponse, SymptomResponse
from app.schemas.mechanic import (
    AssignmentAction,
    FaultOption,
    ManagedAssignment,
    MechanicAppointment,
    MechanicCase,
    MechanicCaseSummary,
    MessageCreate,
    MessageResponse,
    OutcomeDecision,
    OwnerAssignment,
    RepairOutcomeCreate,
    RepairOutcomeResponse,
    SharedContact,
    SharedSymptoms,
    SharedVehicle,
    ShareState,
    ShareUpdate,
)
from app.schemas.service import AppointmentDecision
from app.services.access import ensure_role, get_owned_or_404
from app.services.analytics import AnalyticsRecorder
from app.services.attachments import UrlSigner, extension_for
from app.services.audit import AuditAction, record_audit
from app.services.case_access import CaseAccess, CaseAccessPolicy
from app.services.chronic import ChronicFaults
from app.services.mechanics import storage_unavailable
from app.services.storage import AttachmentStorage, StorageError
from app.triage.rules import RuleSet, SymptomSeverity, TriageLevel

SHARE_POLICY_VERSION = "case-share-v1"

SHARE_LABELS: dict[ShareScope, tuple[str, str]] = {
    ShareScope.SYMPTOMS: (
        "Belirtiler",
        "Belirtiler, uyarı lambaları, açıklamanız ve güvenlik seviyesi.",
    ),
    ShareScope.ATTACHMENTS: ("Ek dosyalar", "Onay verdiğiniz fotoğraf ve ses kayıtları."),
    ShareScope.VEHICLE: ("Araç", "Marka, model, yıl, motor bilgisi ve kilometre."),
    ShareScope.CONTACT: ("İletişim", "Ad soyadınız ve kayıtlı telefon numaranız."),
}

WORKING = (AssignmentStatus.ACCEPTED.value, AssignmentStatus.IN_PROGRESS.value)

ACTIONS: dict[str, tuple[str, AssignmentStatus]] = {
    "accept": (AssignmentStatus.OFFERED.value, AssignmentStatus.ACCEPTED),
    "decline": (AssignmentStatus.OFFERED.value, AssignmentStatus.DECLINED),
    "start": (AssignmentStatus.ACCEPTED.value, AssignmentStatus.IN_PROGRESS),
}


def escape(value: str) -> str:
    return html.escape(value, quote=True)


def _invalid_transition() -> AppError:
    return AppError("invalid_transition", "Bu durum geçişi yapılamaz.", 409)


def _outcome_view(row: RepairOutcome) -> RepairOutcomeResponse:
    return RepairOutcomeResponse(
        id=row.id,
        assignment_id=row.assignment_id,
        confirmed_fault_id=row.confirmed_fault_id,
        confirmed_fault_title=row.confirmed_fault_title,
        diagnosis_summary=row.diagnosis_summary,
        work_summary=row.work_summary,
        parts=list(row.parts_json),
        resolved=row.resolved,
        customer_confirmed=row.customer_confirmed,
        customer_confirmed_at=row.customer_confirmed_at,
        customer_disputed_at=row.customer_disputed_at,
        created_at=row.created_at,
    )


def _optional_outcome(row: RepairOutcome | None) -> RepairOutcomeResponse | None:
    return None if row is None else _outcome_view(row)


class CaseHandoverService:
    def __init__(
        self,
        db: Session,
        settings: Settings,
        rules: RuleSet,
        storage: AttachmentStorage,
        signer: UrlSigner,
        limiter: RateLimiter,
    ) -> None:
        self._db = db
        self._settings = settings
        self._storage = storage
        self._signer = signer
        self._limiter = limiter
        self._repo = MechanicRepository(db)
        self._cases = DiagnosticRepository(db)
        self._resources = ResourceRepository(db)
        self._knowledge = KnowledgeRepository(db)
        self._services = ServiceRepository(db, allow_synthetic=settings.is_development)
        self._policy = CaseAccessPolicy(db, allow_synthetic=settings.is_development)
        self._chronic = ChronicFaults(db, allow_synthetic=settings.is_development)
        self._symptoms = {s.code: s.label for s in rules.symptoms}
        self._lights = {w.code: w.label for w in rules.warning_lights}

    def _audit(
        self, user: User, action: AuditAction, entity: str, entity_id: uuid.UUID, **meta: Any
    ) -> None:
        record_audit(
            self._db,
            action,
            actor_user_id=user.id,
            entity_type=entity,
            entity_id=entity_id,
            metadata=meta,
        )

    def _mechanic_name(self, mechanic_id: uuid.UUID) -> str:
        mechanic = self._repo.mechanic(mechanic_id)
        owner = self._repo.user(mechanic.user_id) if mechanic is not None else None
        return owner.name if owner is not None else ""

    def _transition(self, user: User, assignment: CaseAssignment, target: AssignmentStatus) -> None:
        previous = assignment.status
        assignment.status = target.value
        if previous == AssignmentStatus.OFFERED.value and target in {
            AssignmentStatus.ACCEPTED,
            AssignmentStatus.DECLINED,
        }:
            assignment.responded_at = max(utcnow(), assignment.assigned_at)
        self._audit(
            user,
            AuditAction.ASSIGNMENT_CHANGED,
            "case_assignment",
            assignment.id,
            previous=previous,
            current=target.value,
        )

    # Service manager

    def _managed(self, assignment: CaseAssignment) -> ManagedAssignment:
        return ManagedAssignment(
            id=assignment.id,
            appointment_id=assignment.appointment_id,
            branch_id=assignment.branch_id,
            mechanic_id=assignment.mechanic_id,
            mechanic_name=self._mechanic_name(assignment.mechanic_id),
            status=AssignmentStatus(assignment.status),
            assigned_at=assignment.assigned_at,
            responded_at=assignment.responded_at,
        )

    def assign(
        self,
        user: User,
        branch: ServiceBranch,
        appointment_id: uuid.UUID,
        mechanic_id: uuid.UUID,
    ) -> ManagedAssignment:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        get_owned_or_404(branch, user)
        appointment = self._services.appointment(appointment_id)
        if appointment is None or appointment.branch_id != branch.id:
            raise not_found()
        case = self._cases.lock(appointment.case_id)
        self._db.refresh(appointment)
        if case is None or not self._policy.appointment_active(appointment):
            raise not_found()
        if case.status != CaseStatus.OPEN.value:
            raise AppError("case_closed", "Kapalı vaka atanamaz.", 409)
        mechanic = self._repo.mechanic(mechanic_id)
        if mechanic is None or self._repo.branch_link(branch.id, mechanic.id) is None:
            raise not_found()
        if not self._policy.eligible(mechanic, branch.id):
            raise AppError(
                "mechanic_not_verified", "Vaka yalnızca doğrulanmış ustaya atanabilir.", 409
            )
        if mechanic.user_id == case.owner_user_id:
            raise AppError("self_assignment", "Vaka sahibine atanamaz.", 409)
        if self._repo.open_for_appointment(appointment.id) is not None:
            raise AppError("assignment_exists", "Bu talep için açık bir atama var.", 409)
        previous = self._repo.visible_assignment(case.id, mechanic.id)
        assigned_at = utcnow()
        if previous is not None and assigned_at <= previous.assigned_at:
            assigned_at = previous.assigned_at + timedelta(microseconds=1)
        assignment = CaseAssignment(
            id=uuid.uuid4(),
            case_id=case.id,
            mechanic_id=mechanic.id,
            branch_id=branch.id,
            appointment_id=appointment.id,
            assigned_by_user_id=user.id,
            status=AssignmentStatus.OFFERED.value,
            assigned_at=assigned_at,
        )
        self._repo.add(assignment)
        self._audit(
            user,
            AuditAction.ASSIGNMENT_CREATED,
            "case_assignment",
            assignment.id,
            branch_id=str(branch.id),
            mechanic_id=str(mechanic.id),
        )
        self._db.commit()
        return self._managed(assignment)

    def branch_assignments(
        self, user: User, branch: ServiceBranch, limit: int, offset: int
    ) -> tuple[list[ManagedAssignment], int]:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        get_owned_or_404(branch, user)
        rows, total = self._repo.branch_assignments(branch.id, limit, offset)
        return [self._managed(row) for row in rows], total

    def cancel_assignment(
        self, user: User, branch: ServiceBranch, assignment_id: uuid.UUID
    ) -> ManagedAssignment:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        get_owned_or_404(branch, user)
        assignment = self._repo.assignment(assignment_id)
        if assignment is None or assignment.branch_id != branch.id:
            raise not_found()
        self._cases.lock(assignment.case_id)
        self._db.refresh(assignment)
        if assignment.status not in OPEN_ASSIGNMENTS:
            raise _invalid_transition()
        self._transition(user, assignment, AssignmentStatus.CANCELLED)
        self._db.commit()
        return self._managed(assignment)

    # Owner

    def _can_message(self, assignment: CaseAssignment, case: DiagnosticCase) -> bool:
        mechanic = self._repo.mechanic(assignment.mechanic_id)
        return (
            assignment.status in WORKING
            and case.status == CaseStatus.OPEN.value
            and mechanic is not None
            and self._policy.eligible(mechanic, assignment.branch_id)
            and self._policy.assignment_live(assignment)
            and bool(self._policy.scopes(assignment, case.owner_user_id))
        )

    def _owner_view(self, assignment: CaseAssignment, case: DiagnosticCase) -> OwnerAssignment:
        branch = self._services.branch(assignment.branch_id)
        mechanic = self._repo.mechanic(assignment.mechanic_id)
        granted = {
            share.scope: consent.granted_at
            for share, consent in self._repo.active_shares(assignment.id, case.owner_user_id)
        }
        return OwnerAssignment(
            id=assignment.id,
            case_id=case.id,
            branch_name=branch.name if branch is not None else "",
            mechanic_name=self._mechanic_name(assignment.mechanic_id),
            mechanic_verified=mechanic is not None
            and mechanic.verification_status == VerificationStatus.VERIFIED.value,
            status=AssignmentStatus(assignment.status),
            assigned_at=assignment.assigned_at,
            responded_at=assignment.responded_at,
            active=self._policy.assignment_live(assignment),
            can_message=self._can_message(assignment, case),
            shares=[
                ShareState(
                    scope=scope,
                    label=label,
                    description=description,
                    granted=scope.value in granted,
                    granted_at=granted.get(scope.value),
                )
                for scope, (label, description) in SHARE_LABELS.items()
            ],
            policy_version=SHARE_POLICY_VERSION,
            outcome=_optional_outcome(self._repo.outcome(assignment.id)),
        )

    def _owned_assignment(
        self, user: User, case: DiagnosticCase, assignment_id: uuid.UUID, *, lock: bool = False
    ) -> tuple[DiagnosticCase, CaseAssignment]:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        get_owned_or_404(case, user)
        if lock:
            case = get_owned_or_404(self._cases.lock(case.id), user)
        assignment = self._repo.assignment(assignment_id)
        if assignment is None or assignment.case_id != case.id:
            raise not_found()
        if lock:
            self._db.refresh(assignment)
        return case, assignment

    def owner_assignments(self, user: User, case: DiagnosticCase) -> list[OwnerAssignment]:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        get_owned_or_404(case, user)
        return [self._owner_view(row, case) for row in self._repo.case_assignments(case.id)]

    def update_shares(
        self, user: User, case: DiagnosticCase, assignment_id: uuid.UUID, data: ShareUpdate
    ) -> OwnerAssignment:
        case, assignment = self._owned_assignment(user, case, assignment_id, lock=True)
        if data.policy_version != SHARE_POLICY_VERSION:
            raise AppError("consent_policy_outdated", "Onay metni güncellendi.", 409)
        wanted = {scope.value for scope in data.scopes}
        current = self._repo.active_shares(assignment.id, user.id)
        held = {share.scope for share, _ in current}
        added = wanted - held
        if added and not self._policy.assignment_live(assignment):
            raise AppError("assignment_closed", "Bu atama artık etkin değil.", 409)
        now = utcnow()
        for share, consent in current:
            if share.scope not in wanted:
                consent.withdrawn_at = max(now, consent.granted_at)
        for scope in sorted(added):
            consent = Consent(
                id=uuid.uuid4(),
                user_id=user.id,
                purpose=share_purpose(scope),
                policy_version=SHARE_POLICY_VERSION,
                granted_at=now,
            )
            self._repo.add(consent)
            self._db.flush()
            self._repo.add(
                CaseShare(
                    id=uuid.uuid4(),
                    assignment_id=assignment.id,
                    case_id=case.id,
                    scope=scope,
                    consent_id=consent.id,
                )
            )
        if added or held - wanted:
            self._audit(
                user,
                AuditAction.CASE_SHARE_CHANGED,
                "case_assignment",
                assignment.id,
                granted=sorted(added),
                withdrawn=sorted(held - wanted),
            )
        self._db.commit()
        return self._owner_view(assignment, case)

    def decide_outcome(
        self, user: User, case: DiagnosticCase, assignment_id: uuid.UUID, data: OutcomeDecision
    ) -> OwnerAssignment:
        case, assignment = self._owned_assignment(user, case, assignment_id, lock=True)
        outcome = self._repo.outcome(assignment.id)
        if outcome is None:
            raise not_found()
        self._db.refresh(outcome)
        mechanic = self._repo.mechanic(outcome.mechanic_id)
        if mechanic is not None and mechanic.user_id == user.id:
            raise forbidden("Kendi girdiğiniz sonucu teyit edemezsiniz.", "self_approval")
        if outcome.customer_confirmed or outcome.customer_disputed_at is not None:
            raise _invalid_transition()
        now = utcnow()
        if data.decision == "confirm":
            outcome.customer_confirmed = True
            outcome.customer_confirmed_at = now
            if outcome.resolved:
                case.status = CaseStatus.CLOSED.value
        else:
            outcome.customer_disputed_at = now
            for label in FeedbackRepository(self._db).dispute_labels(case.id):
                self._audit(
                    user,
                    AuditAction.LABEL_DISPUTED,
                    "label_record",
                    label.id,
                    case_id=str(case.id),
                    reason="customer_disputed_outcome",
                )
        self._audit(
            user,
            AuditAction.REPAIR_OUTCOME_DECIDED,
            "repair_outcome",
            outcome.id,
            case_id=str(case.id),
            decision=data.decision,
        )
        AnalyticsRecorder(self._db).outcome_decided(case, outcome)
        self._db.commit()
        return self._owner_view(assignment, case)

    # Mechanic

    def _vehicle(self, case: DiagnosticCase) -> SharedVehicle:
        vehicle = self._resources.get(Vehicle, case.vehicle_id)
        if vehicle is None:
            raise not_found()
        variant = vehicle.variant
        mileage = case.mileage_km if case.mileage_km is not None else vehicle.mileage_km
        if variant is None:
            return SharedVehicle(
                label="Varyantı doğrulanmamış araç",
                make=None,
                model=None,
                model_year=None,
                generation=None,
                body_type=None,
                engine_code=None,
                engine_displacement=None,
                fuel_type=None,
                transmission=None,
                mileage_km=mileage,
            )
        model = variant.model
        parts = [model.make.name, model.name, str(variant.model_year), variant.engine_code]
        return SharedVehicle(
            label=" ".join(part for part in parts if part),
            make=model.make.name,
            model=model.name,
            model_year=variant.model_year,
            generation=variant.generation,
            body_type=variant.body_type,
            engine_code=variant.engine_code,
            engine_displacement=variant.engine_displacement,
            fuel_type=variant.fuel_type,
            transmission=variant.transmission,
            mileage_km=mileage,
        )

    def _shared_symptoms(self, case: DiagnosticCase) -> SharedSymptoms:
        return SharedSymptoms(
            severity=TriageLevel(case.severity),
            symptoms=[
                SymptomResponse(
                    code=row.symptom_code,
                    label=self._symptoms.get(row.symptom_code, row.symptom_code),
                    severity=SymptomSeverity(row.severity),
                    when=row.conditions_json.get("when"),
                    onset=row.conditions_json.get("onset"),
                )
                for row in self._cases.symptoms(case.id)
            ],
            warning_lights=[self._lights.get(code, code) for code in case.warning_lights],
            description=case.description,
        )

    def _contact(self, case: DiagnosticCase) -> SharedContact:
        owner = self._repo.user(case.owner_user_id)
        if owner is None:
            raise not_found()
        return SharedContact(name=owner.name, phone=owner.phone)

    def _summary(self, access: CaseAccess) -> dict[str, Any]:
        assignment, case, appointment = access.assignment, access.case, access.appointment
        chronic = None
        if access.allows(ShareScope.SYMPTOMS) and access.allows(ShareScope.VEHICLE):
            chronic = self._chronic.by_case([case.id]).get(case.id)
        return {
            "case_id": case.id,
            "assignment_id": assignment.id,
            "status": AssignmentStatus(assignment.status),
            "branch_name": access.branch.name,
            "assigned_at": assignment.assigned_at,
            "shared_scopes": [scope for scope in ShareScope if access.allows(scope)],
            "severity": TriageLevel(case.severity) if access.allows(ShareScope.SYMPTOMS) else None,
            "vehicle_label": (
                self._vehicle(case).label if access.allows(ShareScope.VEHICLE) else None
            ),
            "chronic_fault": chronic,
            "appointment": MechanicAppointment(
                requested_at=appointment.requested_at,
                confirmed_at=appointment.confirmed_at,
                status=AppointmentStatus(appointment.status),
            ),
        }

    def _mechanic_view(self, access: CaseAccess) -> MechanicCase:
        case = access.case
        attachments = None
        if access.allows(ShareScope.ATTACHMENTS):
            attachments = [
                AttachmentResponse.model_validate(row)
                for row in self._cases.attachments(case.id)
                if row.consent_status == ConsentStatus.GRANTED.value
            ]
        return MechanicCase(
            **self._summary(access),
            can_message=self._can_message(access.assignment, case),
            symptoms=self._shared_symptoms(case) if access.allows(ShareScope.SYMPTOMS) else None,
            attachments=attachments,
            vehicle=self._vehicle(case) if access.allows(ShareScope.VEHICLE) else None,
            contact=self._contact(case) if access.allows(ShareScope.CONTACT) else None,
            outcome=_optional_outcome(self._repo.outcome(access.assignment.id)),
        )

    def inbox(self, user: User, limit: int, offset: int) -> tuple[list[MechanicCaseSummary], int]:
        ensure_role(user, RoleName.MECHANIC)
        found = self._policy.accessible_cases(user)
        page = found[offset : offset + limit]
        return [MechanicCaseSummary(**self._summary(access)) for access in page], len(found)

    def read(self, user: User, case_id: uuid.UUID) -> MechanicCase:
        ensure_role(user, RoleName.MECHANIC)
        return self._mechanic_view(self._policy.case_access(user, case_id))

    def act(self, user: User, case_id: uuid.UUID, data: AssignmentAction) -> MechanicCase | None:
        ensure_role(user, RoleName.MECHANIC)
        access = self._policy.case_access(user, case_id, lock=True)
        required, target = ACTIONS[data.action]
        if access.assignment.status != required:
            raise _invalid_transition()
        if target is not AssignmentStatus.DECLINED and access.case.status != CaseStatus.OPEN.value:
            raise AppError("case_closed", "Kapalı vaka üzerinde çalışılamaz.", 409)
        self._transition(user, access.assignment, target)
        self._db.commit()
        if target is AssignmentStatus.DECLINED:
            return None
        return self._mechanic_view(access)

    def decide_appointment(
        self, user: User, case_id: uuid.UUID, data: AppointmentDecision
    ) -> MechanicCase | None:
        ensure_role(user, RoleName.MECHANIC)
        access = self._policy.case_access(user, case_id, lock=True)
        if access.assignment.status not in WORKING:
            raise _invalid_transition()
        self._services.lock_branch(access.branch.id)
        appointment = access.appointment
        self._db.refresh(appointment)
        if not self._policy.appointment_active(appointment):
            raise not_found()
        if appointment.status != AppointmentStatus.REQUESTED.value:
            raise AppError("invalid_transition", "Bu talep zaten sonuçlanmış.", 409)
        if data.decision == "confirm":
            appointment.status = AppointmentStatus.CONFIRMED.value
            appointment.confirmed_at = utcnow()
        else:
            appointment.status = AppointmentStatus.REJECTED.value
            self._transition(user, access.assignment, AssignmentStatus.CANCELLED)
        self._audit(
            user,
            AuditAction.APPOINTMENT_DECIDED,
            "appointment",
            appointment.id,
            status=appointment.status,
        )
        AnalyticsRecorder(self._db).appointment_decided(appointment)
        self._db.commit()
        return self._mechanic_view(access) if data.decision == "confirm" else None

    # Attachments

    def attachment_url(
        self, user: User, case_id: uuid.UUID, attachment_id: uuid.UUID
    ) -> DownloadUrlResponse:
        ensure_role(user, RoleName.MECHANIC)
        access = self._policy.case_access(user, case_id, scope=ShareScope.ATTACHMENTS)
        attachment = self._cases.attachment(access.case.id, attachment_id)
        if attachment is None or attachment.consent_status != ConsentStatus.GRANTED.value:
            raise not_found()
        expires = int(time.time()) + self._settings.attachment_url_ttl_seconds
        signature = self._signer.sign(attachment.id, user.id, expires)
        path = f"/mechanic/cases/{case_id}/attachments/{attachment.id}/content"
        return DownloadUrlResponse(
            url=f"{path}?expires={expires}&signature={signature}",
            expires_at=datetime.fromtimestamp(expires, UTC),
        )

    def download_attachment(
        self,
        user: User,
        case_id: uuid.UUID,
        attachment_id: uuid.UUID,
        expires: int,
        signature: str,
    ) -> tuple[bytes, str, str]:
        ensure_role(user, RoleName.MECHANIC)
        access = self._policy.case_access(user, case_id, scope=ShareScope.ATTACHMENTS)
        attachment = self._cases.attachment(access.case.id, attachment_id)
        if attachment is None or attachment.consent_status != ConsentStatus.GRANTED.value:
            raise not_found()
        if not self._signer.verify(attachment.id, user.id, expires, signature):
            raise forbidden("İndirme bağlantısı geçersiz.", "invalid_signature")
        if expires <= int(time.time()):
            raise forbidden("İndirme bağlantısının süresi doldu.", "signature_expired")
        try:
            content = self._storage.get(attachment.storage_key)
        except StorageError:
            raise storage_unavailable() from None
        self._audit(
            user,
            AuditAction.ATTACHMENT_ACCESSED,
            "case_attachment",
            attachment.id,
            case_id=str(case_id),
            assignment_id=str(access.assignment.id),
        )
        self._db.commit()
        filename = f"ek-{attachment.id.hex[:8]}.{extension_for(attachment.media_type)}"
        return content, attachment.media_type, filename

    # Messages

    @staticmethod
    def _message_view(row: CaseMessage, case: DiagnosticCase, user: User) -> MessageResponse:
        return MessageResponse(
            id=row.id,
            assignment_id=row.assignment_id,
            sender="owner" if row.sender_user_id == case.owner_user_id else "mechanic",
            mine=row.sender_user_id == user.id,
            kind=MessageKind(row.kind),
            body=row.body,
            created_at=row.created_at,
        )

    def _messages(
        self, user: User, case: DiagnosticCase, assignment: CaseAssignment, limit: int, offset: int
    ) -> tuple[list[MessageResponse], int]:
        rows, total = self._repo.messages(assignment.id, limit, offset)
        return [self._message_view(row, case, user) for row in rows], total

    def _send(
        self, user: User, case: DiagnosticCase, assignment: CaseAssignment, data: MessageCreate
    ) -> MessageResponse:
        if not self._can_message(assignment, case):
            raise AppError("messaging_closed", "Bu atama için mesajlaşma açık değil.", 409)
        if user.id == case.owner_user_id and data.kind is not MessageKind.MESSAGE:
            raise AppError(
                "invalid_message_kind", "Bu mesaj türünü yalnızca usta gönderebilir.", 422
            )
        self._limiter.consume(
            Limit("case_message_user", str(user.id), self._settings.case_messages_max_per_user),
            Limit(
                "case_message_assignment",
                f"{assignment.id}:{user.id}",
                self._settings.case_messages_max_per_assignment,
            ),
        )
        _, total = self._repo.messages(assignment.id, 1, 0)
        now = utcnow()
        if total:
            [last], _ = self._repo.messages(assignment.id, 1, total - 1)
            if now <= last.created_at:
                now = last.created_at + timedelta(microseconds=1)
        row = CaseMessage(
            id=uuid.uuid4(),
            case_id=case.id,
            assignment_id=assignment.id,
            sender_user_id=user.id,
            kind=data.kind.value,
            body=escape(data.body),
            created_at=now,
        )
        self._repo.add(row)
        self._audit(
            user,
            AuditAction.CASE_MESSAGE_SENT,
            "case_message",
            row.id,
            assignment_id=str(assignment.id),
            kind=data.kind.value,
        )
        self._db.commit()
        return self._message_view(row, case, user)

    def mechanic_messages(
        self, user: User, case_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[MessageResponse], int]:
        ensure_role(user, RoleName.MECHANIC)
        access = self._policy.case_access(user, case_id)
        return self._messages(user, access.case, access.assignment, limit, offset)

    def mechanic_send(self, user: User, case_id: uuid.UUID, data: MessageCreate) -> MessageResponse:
        ensure_role(user, RoleName.MECHANIC)
        access = self._policy.case_access(user, case_id, lock=True)
        return self._send(user, access.case, access.assignment, data)

    def owner_messages(
        self,
        user: User,
        case: DiagnosticCase,
        assignment_id: uuid.UUID,
        limit: int,
        offset: int,
    ) -> tuple[list[MessageResponse], int]:
        case, assignment = self._owned_assignment(user, case, assignment_id)
        return self._messages(user, case, assignment, limit, offset)

    def owner_send(
        self, user: User, case: DiagnosticCase, assignment_id: uuid.UUID, data: MessageCreate
    ) -> MessageResponse:
        case, assignment = self._owned_assignment(user, case, assignment_id, lock=True)
        return self._send(user, case, assignment, data)

    # Outcomes

    def _live_faults(self) -> list[KnowledgeVersion]:
        versions = self._knowledge.live_versions()
        if self._settings.is_development:
            return versions
        return [v for v in versions if not v.content_json.get("is_synthetic")]

    def fault_options(self, user: User, case_id: uuid.UUID) -> list[FaultOption]:
        ensure_role(user, RoleName.MECHANIC)
        self._policy.case_access(user, case_id)
        options = [
            FaultOption(
                fault_id=version.fault_id,
                title=str(version.content_json["title"]),
                is_synthetic=bool(version.content_json.get("is_synthetic")),
            )
            for version in self._live_faults()
        ]
        return sorted(options, key=lambda option: (option.title, option.fault_id))

    def record_outcome(
        self, user: User, case_id: uuid.UUID, data: RepairOutcomeCreate
    ) -> RepairOutcomeResponse:
        ensure_role(user, RoleName.MECHANIC)
        access = self._policy.case_access(user, case_id, lock=True)
        assignment = access.assignment
        if assignment.status not in WORKING or self._repo.outcome(assignment.id) is not None:
            raise _invalid_transition()
        if access.case.status != CaseStatus.OPEN.value:
            raise AppError("case_closed", "Kapalı vakaya sonuç girilemez.", 409)
        title: str | None = None
        if data.confirmed_fault_id is not None:
            version = next(
                (v for v in self._live_faults() if v.fault_id == data.confirmed_fault_id), None
            )
            if version is None:
                raise AppError("unknown_fault", "Seçilen arıza kaydı yayında değil.", 422)
            title = str(version.content_json["title"])
        outcome = RepairOutcome(
            id=uuid.uuid4(),
            case_id=access.case.id,
            assignment_id=assignment.id,
            mechanic_id=assignment.mechanic_id,
            confirmed_fault_id=data.confirmed_fault_id,
            confirmed_fault_title=title,
            diagnosis_summary=escape(data.diagnosis_summary),
            work_summary=escape(data.work_summary),
            parts_json=[{"name": escape(p.name), "quantity": p.quantity} for p in data.parts],
            resolved=data.resolved,
            customer_confirmed=False,
            customer_confirmed_at=None,
            customer_disputed_at=None,
        )
        self._repo.add(outcome)
        self._transition(user, assignment, AssignmentStatus.COMPLETED)
        self._audit(
            user,
            AuditAction.REPAIR_OUTCOME_RECORDED,
            "repair_outcome",
            outcome.id,
            case_id=str(access.case.id),
            assignment_id=str(assignment.id),
            resolved=data.resolved,
        )
        self._db.commit()
        return _outcome_view(outcome)
