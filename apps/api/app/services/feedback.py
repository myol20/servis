"""ML consent, suggestion feedback and expert labeling."""

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, forbidden, not_found
from app.ml.quality import CaseFacts, QualityGate
from app.models import (
    Consent,
    DiagnosticCase,
    DiagnosticSuggestion,
    LabelRecord,
    RepairOutcome,
    RoleName,
    SuggestionFeedback,
    User,
)
from app.models.base import utcnow
from app.models.enums import (
    AssignmentStatus,
    ConfidenceBand,
    FeedbackAuthor,
    FeedbackVerdict,
    LabelerKind,
    LabelStatus,
    ShareScope,
)
from app.repositories.diagnostic import DiagnosticRepository
from app.repositories.feedback import (
    ACTIVE_LABELS,
    ML_POLICY_VERSION,
    ML_PURPOSE,
    FeedbackRepository,
)
from app.repositories.mechanic import MechanicRepository
from app.schemas.diagnostic import SymptomResponse
from app.schemas.feedback import (
    FeedbackInput,
    LabelCreate,
    LabelingCase,
    LabelResponse,
    LabelReview,
    MlConsent,
    SuggestionView,
)
from app.schemas.mechanic import SharedVehicle
from app.services.access import ensure_role, get_owned_or_404
from app.services.audit import AuditAction, record_audit
from app.services.case_access import CaseAccess, CaseAccessPolicy
from app.services.case_handover import WORKING, _outcome_view
from app.triage.rules import RuleSet, SymptomSeverity, TriageLevel

FEEDBACK_STATUSES = (*WORKING, AssignmentStatus.COMPLETED.value)

REVIEW_TRANSITIONS: dict[str, tuple[frozenset[str], LabelStatus]] = {
    "verify": (
        frozenset({LabelStatus.PROPOSED.value, LabelStatus.DISPUTED.value}),
        LabelStatus.VERIFIED,
    ),
    "dispute": (
        frozenset({LabelStatus.PROPOSED.value, LabelStatus.VERIFIED.value}),
        LabelStatus.DISPUTED,
    ),
    "reject": (frozenset(ACTIVE_LABELS), LabelStatus.REJECTED),
}


def _vehicle_view(facts: CaseFacts) -> SharedVehicle:
    variant = facts.variant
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
            mileage_km=facts.mileage_km,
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
        mileage_km=facts.mileage_km,
    )


class FeedbackService:
    def __init__(self, db: Session, settings: Settings, rules: RuleSet) -> None:
        self._db = db
        self._settings = settings
        self._rules = rules
        self._repo = FeedbackRepository(db)
        self._cases = DiagnosticRepository(db)
        self._mechanics = MechanicRepository(db)
        self._policy = CaseAccessPolicy(db, allow_synthetic=settings.is_development)
        self._symptoms = {s.code: s.label for s in rules.symptoms}
        self._lights = {w.code: w.label for w in rules.warning_lights}

    def _gate(self) -> QualityGate:
        return QualityGate(self._db, self._rules, allow_synthetic=self._settings.is_development)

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

    # Consent

    def ml_consent(self, user: User) -> MlConsent:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        consent = self._repo.ml_consent(user.id)
        return MlConsent(
            purpose="ml_training_data",
            granted=consent is not None,
            granted_at=consent.granted_at if consent is not None else None,
            policy_version=ML_POLICY_VERSION,
        )

    def _withdraw_open(self, user: User) -> None:
        now = utcnow()
        for consent in self._repo.open_ml_consents(user.id):
            consent.withdrawn_at = max(now, consent.granted_at)
            self._audit(user, AuditAction.ML_CONSENT_WITHDRAWN, "consent", consent.id)
        self._db.flush()

    def grant_ml_consent(self, user: User, granted: bool, policy_version: str) -> MlConsent:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        if granted is not True:
            raise forbidden("ML veri izni açıkça verilmelidir.", "ml_consent_required")
        if policy_version != ML_POLICY_VERSION:
            raise AppError("consent_policy_outdated", "İzin metni güncellendi.", 409)
        self._repo.lock_user(user.id)
        if self._repo.ml_consent(user.id) is None:
            self._withdraw_open(user)
            granted_at = utcnow()
            previous = self._repo.latest_ml_grant(user.id)
            if previous is not None and granted_at <= previous.granted_at:
                granted_at = previous.granted_at + timedelta(microseconds=1)
            consent = Consent(
                id=uuid.uuid4(),
                user_id=user.id,
                purpose=ML_PURPOSE,
                policy_version=ML_POLICY_VERSION,
                granted_at=granted_at,
            )
            self._repo.add(consent)
            self._audit(
                user,
                AuditAction.ML_CONSENT_GRANTED,
                "consent",
                consent.id,
                policy_version=ML_POLICY_VERSION,
            )
        self._db.commit()
        return self.ml_consent(user)

    def withdraw_ml_consent(self, user: User) -> None:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        self._repo.lock_user(user.id)
        self._withdraw_open(user)
        self._db.commit()

    def _require_ml_consent(self, case: DiagnosticCase) -> None:
        if self._repo.ml_consent(case.owner_user_id) is None:
            raise AppError("ml_consent_required", "Vaka sahibi ML veri izni vermemiş.", 409)

    # Suggestion feedback

    def _suggestion_view(self, row: DiagnosticSuggestion, user: User) -> SuggestionView:
        version = self._repo.knowledge_version(row.knowledge_version_id)
        mine = self._repo.feedback(row.id, user.id)
        return SuggestionView(
            id=row.id,
            evaluation_id=row.evaluation_id,
            fault_id=row.fault_id,
            title=str(version.content_json["title"]) if version is not None else "",
            rank=row.rank,
            confidence_band=ConfidenceBand(row.confidence_band),
            engine_version=row.engine_version,
            kb_version=row.kb_version,
            my_feedback=FeedbackVerdict(mine.verdict) if mine is not None else None,
        )

    def _suggestions(self, case: DiagnosticCase, user: User) -> list[SuggestionView]:
        return [self._suggestion_view(row, user) for row in self._repo.latest_suggestions(case.id)]

    def _save_feedback(
        self,
        user: User,
        case: DiagnosticCase,
        suggestion_id: uuid.UUID,
        data: FeedbackInput,
        kind: FeedbackAuthor,
    ) -> SuggestionView:
        suggestion = self._repo.suggestion(case.id, suggestion_id)
        if suggestion is None:
            raise not_found()
        row = self._repo.feedback(suggestion.id, user.id)
        if row is None:
            row = SuggestionFeedback(
                id=uuid.uuid4(),
                case_id=case.id,
                suggestion_id=suggestion.id,
                author_user_id=user.id,
                author_kind=kind.value,
                verdict=data.verdict.value,
            )
            self._repo.add(row)
        else:
            row.verdict = data.verdict.value
        self._audit(
            user,
            AuditAction.SUGGESTION_FEEDBACK_SAVED,
            "suggestion_feedback",
            row.id,
            case_id=str(case.id),
            author_kind=kind.value,
            verdict=data.verdict.value,
        )
        self._db.commit()
        return self._suggestion_view(suggestion, user)

    def owner_suggestions(self, user: User, case: DiagnosticCase) -> list[SuggestionView]:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        return self._suggestions(get_owned_or_404(case, user), user)

    def owner_feedback(
        self, user: User, case: DiagnosticCase, suggestion_id: uuid.UUID, data: FeedbackInput
    ) -> SuggestionView:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        get_owned_or_404(case, user)
        case = get_owned_or_404(self._cases.lock(case.id), user)
        return self._save_feedback(user, case, suggestion_id, data, FeedbackAuthor.OWNER)

    def _mechanic_access(self, user: User, case_id: uuid.UUID, *, lock: bool) -> CaseAccess:
        ensure_role(user, RoleName.MECHANIC)
        access = self._policy.case_access(user, case_id, lock=lock, scope=ShareScope.SYMPTOMS)
        # Suggestions and labels are tied to the vehicle variant.
        if not access.allows(ShareScope.VEHICLE):
            raise not_found()
        if access.assignment.status not in FEEDBACK_STATUSES:
            raise AppError("invalid_transition", "Önce vakayı kabul etmelisiniz.", 409)
        return access

    def mechanic_suggestions(self, user: User, case_id: uuid.UUID) -> list[SuggestionView]:
        access = self._mechanic_access(user, case_id, lock=False)
        return self._suggestions(access.case, user)

    def mechanic_feedback(
        self, user: User, case_id: uuid.UUID, suggestion_id: uuid.UUID, data: FeedbackInput
    ) -> SuggestionView:
        access = self._mechanic_access(user, case_id, lock=True)
        return self._save_feedback(user, access.case, suggestion_id, data, FeedbackAuthor.MECHANIC)

    # Labels

    def _create_label(
        self,
        user: User,
        case: DiagnosticCase,
        outcome: RepairOutcome,
        data: LabelCreate,
        kind: LabelerKind,
    ) -> LabelResponse:
        self._require_ml_consent(case)
        if outcome.customer_disputed_at is not None:
            raise AppError("outcome_disputed", "İtiraz edilmiş sonuç etiketlenemez.", 409)
        version = self._gate().live_fault(data.confirmed_fault_id)
        if version is None:
            raise AppError("unknown_fault", "Seçilen arıza kaydı yayında değil.", 422)
        active = [
            label
            for label in self._repo.case_labels(case.id)
            if label.label_status in ACTIVE_LABELS
        ]
        if any(label.labeled_by_user_id == user.id for label in active):
            raise AppError("label_exists", "Bu vaka için etkin bir etiketiniz var.", 409)
        conflict = any(
            label.confirmed_fault_id != data.confirmed_fault_id
            or label.label_status == LabelStatus.DISPUTED.value
            for label in active
        )
        if conflict:
            for other in self._repo.dispute_labels(case.id):
                self._audit(
                    user,
                    AuditAction.LABEL_DISPUTED,
                    "label_record",
                    other.id,
                    case_id=str(case.id),
                    reason="conflicting_labels",
                )
        status = LabelStatus.DISPUTED if conflict else LabelStatus.PROPOSED
        label = LabelRecord(
            id=uuid.uuid4(),
            case_id=case.id,
            repair_outcome_id=outcome.id,
            confirmed_fault_id=data.confirmed_fault_id,
            knowledge_version_id=version.id,
            labeled_by_user_id=user.id,
            labeler_kind=kind.value,
            verification_method=data.verification_method.value,
            label_status=status.value,
        )
        self._repo.add(label)
        self._audit(
            user,
            AuditAction.LABEL_CREATED,
            "label_record",
            label.id,
            case_id=str(case.id),
            labeler_kind=kind.value,
            status=status.value,
        )
        self._db.commit()
        return LabelResponse.model_validate(label)

    def mechanic_label(self, user: User, case_id: uuid.UUID, data: LabelCreate) -> LabelResponse:
        access = self._mechanic_access(user, case_id, lock=True)
        outcome = self._mechanics.outcome(access.assignment.id)
        if outcome is None or outcome.id != data.repair_outcome_id:
            raise not_found()
        return self._create_label(user, access.case, outcome, data, LabelerKind.MECHANIC)

    def mechanic_labels(self, user: User, case_id: uuid.UUID) -> list[LabelResponse]:
        access = self._mechanic_access(user, case_id, lock=False)
        outcome = self._mechanics.outcome(access.assignment.id)
        if outcome is None:
            return []
        return [
            LabelResponse.model_validate(label)
            for label in self._repo.case_labels(access.case.id)
            if label.repair_outcome_id == outcome.id
        ]

    def _expert_case(self, user: User, case_id: uuid.UUID) -> DiagnosticCase:
        ensure_role(user, RoleName.TECHNICAL_EDITOR)
        case = self._cases.lock(case_id)
        if case is None or case.owner_user_id == user.id:
            raise not_found()
        if self._repo.ml_consent(case.owner_user_id) is None:
            raise not_found()
        return case

    def expert_label(self, user: User, case_id: uuid.UUID, data: LabelCreate) -> LabelResponse:
        case = self._expert_case(user, case_id)
        outcome = self._repo.outcome(data.repair_outcome_id)
        if outcome is None or outcome.case_id != case.id:
            raise not_found()
        return self._create_label(user, case, outcome, data, LabelerKind.EXPERT)

    def _labeling_view(self, gate: QualityGate, case: DiagnosticCase) -> LabelingCase:
        result = gate.check(case)
        facts = result.facts
        return LabelingCase(
            case_id=case.id,
            severity=TriageLevel(case.severity),
            vehicle=_vehicle_view(facts),
            symptoms=[
                SymptomResponse(
                    code=row.symptom_code,
                    label=self._symptoms.get(row.symptom_code, row.symptom_code),
                    severity=SymptomSeverity(row.severity),
                    when=row.conditions_json.get("when"),
                    onset=row.conditions_json.get("onset"),
                )
                for row in facts.symptoms
            ],
            warning_lights=[self._lights.get(code, code) for code in case.warning_lights],
            outcomes=[_outcome_view(row) for row in facts.outcomes],
            labels=[LabelResponse.model_validate(row) for row in facts.labels],
            quality_issues=list(result.issues),
        )

    def queue(self, user: User, limit: int, offset: int) -> tuple[list[LabelingCase], int]:
        ensure_role(user, RoleName.TECHNICAL_EDITOR)
        rows, total = self._repo.labeling_queue(user.id, limit, offset)
        gate = self._gate()
        return [self._labeling_view(gate, case) for case in rows], total

    def review(self, user: User, label_id: uuid.UUID, data: LabelReview) -> LabelResponse:
        ensure_role(user, RoleName.TECHNICAL_EDITOR)
        label = self._repo.label(label_id)
        if label is None:
            raise not_found()
        case = self._expert_case(user, label.case_id)
        self._db.refresh(label)
        if label.labeled_by_user_id == user.id:
            raise forbidden("Kendi etiketinizi inceleyemezsiniz.", "self_approval")
        allowed, target = REVIEW_TRANSITIONS[data.decision]
        if label.label_status not in allowed:
            raise AppError("invalid_transition", "Bu durum geçişi yapılamaz.", 409)
        if target is LabelStatus.VERIFIED:
            gate = self._gate()
            facts = gate.facts(case)
            issues = [i for i in gate.inspect(facts, label) if i != "disputed_label"]
            if any(
                other.id != label.id and other.label_status == LabelStatus.DISPUTED.value
                for other in facts.labels
            ):
                issues.append("disputed_label")
            if issues:
                raise AppError(
                    "label_quality_failed",
                    "Etiket kalite kontrolünden geçmedi: " + ", ".join(issues),
                    409,
                )
        previous = label.label_status
        label.label_status = target.value
        label.reviewed_by_user_id = user.id
        label.reviewed_at = utcnow()
        self._audit(
            user,
            AuditAction.LABEL_REVIEWED,
            "label_record",
            label.id,
            case_id=str(case.id),
            previous=previous,
            current=target.value,
        )
        self._db.commit()
        return LabelResponse.model_validate(label)
