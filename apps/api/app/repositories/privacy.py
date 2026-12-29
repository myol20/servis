import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, Select, delete, select, update
from sqlalchemy.orm import Session

from app.models import (
    AnalyticsEvent,
    AnalyticsSubject,
    Appointment,
    AuditLog,
    AuthSession,
    Base,
    BranchMechanic,
    CaseAssignment,
    CaseAttachment,
    CaseMessage,
    CaseShare,
    CaseSymptom,
    Consent,
    DiagnosticCase,
    DiagnosticSuggestion,
    LabelRecord,
    MaintenanceRecord,
    Mechanic,
    MechanicDocument,
    MfaCredential,
    PasswordResetToken,
    PhoneVerification,
    RepairOutcome,
    ServiceApplication,
    ServiceBranch,
    ServiceCompany,
    SuggestionFeedback,
    TriageRecord,
    User,
    VariantVerificationRequest,
    Vehicle,
    VehicleMileageEntry,
    VerificationStatus,
)
from app.models.enums import AssignmentStatus

_OPEN_ASSIGNMENTS = (
    AssignmentStatus.OFFERED.value,
    AssignmentStatus.ACCEPTED.value,
    AssignmentStatus.IN_PROGRESS.value,
)


class PrivacyRepository:
    """Reads and erases the personal data tied to one account."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def _all[T: Base](self, model: type[T], where: ColumnElement[bool]) -> list[T]:
        query: Select[Any] = select(model).where(where).order_by(model.id)  # type: ignore[attr-defined]
        return list(self._db.scalars(query).unique())

    def lock_user(self, user_id: uuid.UUID) -> User | None:
        return self._db.scalar(select(User).where(User.id == user_id).with_for_update())

    def vehicles(self, user_id: uuid.UUID) -> list[Vehicle]:
        return self._all(Vehicle, Vehicle.owner_user_id == user_id)

    def mechanic(self, user_id: uuid.UUID) -> Mechanic | None:
        return self._db.scalar(select(Mechanic).where(Mechanic.user_id == user_id))

    def _case_ids(self, user_id: uuid.UUID) -> Select[Any]:
        return select(DiagnosticCase.id).where(DiagnosticCase.owner_user_id == user_id)

    def _analytics_refs(self, user_id: uuid.UUID) -> Select[Any]:
        consents = select(Consent.id).where(Consent.user_id == user_id)
        return select(AnalyticsSubject.subject_ref).where(AnalyticsSubject.consent_id.in_(consents))

    def sections(self, user_id: uuid.UUID) -> dict[str, Sequence[Base]]:
        vehicles = select(Vehicle.id).where(Vehicle.owner_user_id == user_id)
        cases = self._case_ids(user_id)
        mechanic = self.mechanic(user_id)
        result: dict[str, Sequence[Base]] = {
            "consents": self._all(Consent, Consent.user_id == user_id),
            "sessions": self._all(AuthSession, AuthSession.user_id == user_id),
            "mileage_history": self._all(
                VehicleMileageEntry, VehicleMileageEntry.vehicle_id.in_(vehicles)
            ),
            "maintenance_records": self._all(
                MaintenanceRecord, MaintenanceRecord.vehicle_id.in_(vehicles)
            ),
            "variant_requests": self._all(
                VariantVerificationRequest,
                VariantVerificationRequest.requested_by_user_id == user_id,
            ),
            "diagnostic_cases": self._all(DiagnosticCase, DiagnosticCase.owner_user_id == user_id),
            "case_symptoms": self._all(CaseSymptom, CaseSymptom.case_id.in_(cases)),
            "case_attachments": self._all(CaseAttachment, CaseAttachment.case_id.in_(cases)),
            "triage_results": self._all(TriageRecord, TriageRecord.case_id.in_(cases)),
            "diagnostic_suggestions": self._all(
                DiagnosticSuggestion, DiagnosticSuggestion.case_id.in_(cases)
            ),
            "appointments": self._all(Appointment, Appointment.user_id == user_id),
            "case_assignments": self._all(CaseAssignment, CaseAssignment.case_id.in_(cases)),
            "case_shares": self._all(CaseShare, CaseShare.case_id.in_(cases)),
            "case_messages": self._all(
                CaseMessage,
                CaseMessage.case_id.in_(cases) | (CaseMessage.sender_user_id == user_id),
            ),
            "repair_outcomes": self._all(RepairOutcome, RepairOutcome.case_id.in_(cases)),
            "suggestion_feedback": self._all(
                SuggestionFeedback, SuggestionFeedback.author_user_id == user_id
            ),
            "labels_authored": self._all(LabelRecord, LabelRecord.labeled_by_user_id == user_id),
            "service_applications": self._all(
                ServiceApplication, ServiceApplication.applicant_user_id == user_id
            ),
            "managed_companies": self._all(
                ServiceCompany, ServiceCompany.manager_user_id == user_id
            ),
            "phone_verifications": self._all(
                PhoneVerification, PhoneVerification.requested_by_user_id == user_id
            ),
            "audit_events": self._all(AuditLog, AuditLog.actor_user_id == user_id),
            "analytics_events": self._all(
                AnalyticsEvent, AnalyticsEvent.subject_ref.in_(self._analytics_refs(user_id))
            ),
        }
        if mechanic is not None:
            result["mechanic_profile"] = [mechanic]
            result["mechanic_documents"] = self._all(
                MechanicDocument, MechanicDocument.mechanic_id == mechanic.id
            )
            result["mechanic_assignments"] = self._all(
                CaseAssignment, CaseAssignment.mechanic_id == mechanic.id
            )
            result["mechanic_repair_outcomes"] = self._all(
                RepairOutcome, RepairOutcome.mechanic_id == mechanic.id
            )
        return result

    def attachment_keys(self, user_id: uuid.UUID) -> list[str]:
        return list(
            self._db.scalars(
                select(CaseAttachment.storage_key).where(
                    CaseAttachment.case_id.in_(self._case_ids(user_id))
                )
            )
        )

    def _delete(self, model: type[Base], where: ColumnElement[bool]) -> None:
        self._db.execute(delete(model).where(where).execution_options(synchronize_session=False))

    def _update(self, model: type[Base], where: ColumnElement[bool], **values: Any) -> None:
        self._db.execute(
            update(model).where(where).values(**values).execution_options(synchronize_session=False)
        )

    def erase(self, user_id: uuid.UUID, now: datetime, redacted_message: str) -> list[str]:
        """Erase personal records; returns mechanic document keys to discard after commit."""
        document_keys: list[str] = []
        mechanic = self.mechanic(user_id)
        if mechanic is not None:
            document_keys = list(
                self._db.scalars(
                    select(MechanicDocument.storage_key).where(
                        MechanicDocument.mechanic_id == mechanic.id
                    )
                )
            )
            self._delete(MechanicDocument, MechanicDocument.mechanic_id == mechanic.id)
            self._delete(BranchMechanic, BranchMechanic.mechanic_id == mechanic.id)
            self._update(
                CaseAssignment,
                (CaseAssignment.mechanic_id == mechanic.id)
                & CaseAssignment.status.in_(_OPEN_ASSIGNMENTS),
                status=AssignmentStatus.CANCELLED.value,
                updated_at=now,
            )
            # The profile row stays so customers keep their repair history.
            self._update(
                Mechanic,
                Mechanic.id == mechanic.id,
                verification_status=VerificationStatus.SUSPENDED.value,
                credentials_summary=None,
                specialties=None,
                review_note=None,
            )

        companies = select(ServiceCompany.id).where(ServiceCompany.manager_user_id == user_id)
        self._update(
            ServiceBranch,
            ServiceBranch.company_id.in_(companies),
            active=False,
            verification_status=VerificationStatus.SUSPENDED.value,
        )
        self._update(
            ServiceCompany,
            ServiceCompany.manager_user_id == user_id,
            manager_user_id=None,
            verification_status=VerificationStatus.SUSPENDED.value,
        )
        self._update(
            ServiceApplication,
            ServiceApplication.applicant_user_id == user_id,
            applicant_user_id=None,
            notes=None,
        )
        self._delete(PhoneVerification, PhoneVerification.requested_by_user_id == user_id)

        self._delete(Vehicle, Vehicle.owner_user_id == user_id)
        self._delete(DiagnosticCase, DiagnosticCase.owner_user_id == user_id)
        self._delete(Appointment, Appointment.user_id == user_id)
        refs = list(self._db.scalars(self._analytics_refs(user_id)))
        if refs:
            self._delete(AnalyticsEvent, AnalyticsEvent.subject_ref.in_(refs))
            self._delete(AnalyticsSubject, AnalyticsSubject.subject_ref.in_(refs))
        self._delete(Consent, Consent.user_id == user_id)
        self._delete(SuggestionFeedback, SuggestionFeedback.author_user_id == user_id)
        self._update(CaseMessage, CaseMessage.sender_user_id == user_id, body=redacted_message)
        self._delete(MfaCredential, MfaCredential.user_id == user_id)
        self._delete(PasswordResetToken, PasswordResetToken.user_id == user_id)
        self._delete(AuthSession, AuthSession.user_id == user_id)
        return document_keys
