"""Quality gate deciding whether a case label may enter a training dataset."""

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.knowledge.matching import scope_reasons
from app.models import (
    CaseAssignment,
    CaseSymptom,
    DiagnosticCase,
    KnowledgeVersion,
    LabelRecord,
    Mechanic,
    RepairOutcome,
    RoleName,
    User,
    UserStatus,
    VariantStatus,
    Vehicle,
    VehicleVariant,
    VerificationStatus,
)
from app.models.enums import LabelerKind, LabelStatus, VerificationMethod
from app.repositories.diagnostic import DiagnosticRepository
from app.repositories.feedback import ACTIVE_LABELS, FeedbackRepository
from app.repositories.knowledge import KnowledgeRepository
from app.repositories.mechanic import MechanicRepository
from app.repositories.service import ServiceRepository
from app.triage.rules import RuleSet


@dataclass(frozen=True)
class CaseFacts:
    case: DiagnosticCase
    vehicle: Vehicle
    variant: VehicleVariant | None
    symptoms: tuple[CaseSymptom, ...]
    mileage_km: int | None
    labels: tuple[LabelRecord, ...]
    outcomes: tuple[RepairOutcome, ...]


@dataclass(frozen=True)
class QualityResult:
    facts: CaseFacts
    issues: tuple[str, ...]
    label: LabelRecord | None = None
    outcome: RepairOutcome | None = None
    assignment: CaseAssignment | None = None
    version: KnowledgeVersion | None = None

    @property
    def passed(self) -> bool:
        return not self.issues and self.label is not None


def is_active(user: User | None) -> bool:
    return user is not None and user.status == UserStatus.ACTIVE.value


def is_expert(user: User | None) -> bool:
    return user is not None and is_active(user) and user.has_role(RoleName.TECHNICAL_EDITOR)


class QualityGate:
    def __init__(self, db: Session, rules: RuleSet, *, allow_synthetic: bool) -> None:
        self._db = db
        self._allow_synthetic = allow_synthetic
        self._repo = FeedbackRepository(db)
        self._cases = DiagnosticRepository(db)
        self._mechanics = MechanicRepository(db)
        self._services = ServiceRepository(db, allow_synthetic=allow_synthetic)
        self._symptom_codes = frozenset(s.code for s in rules.symptoms)
        self._light_codes = frozenset(w.code for w in rules.warning_lights)
        self._live = {
            v.fault_id: v
            for v in KnowledgeRepository(db).live_versions()
            if allow_synthetic or not v.content_json.get("is_synthetic")
        }

    def live_fault(self, fault_id: uuid.UUID) -> KnowledgeVersion | None:
        return self._live.get(fault_id)

    def facts(self, case: DiagnosticCase) -> CaseFacts:
        vehicle = self._db.get(Vehicle, case.vehicle_id)
        if vehicle is None:
            raise LookupError("case without vehicle")
        variant = (
            vehicle.variant if vehicle.variant_status == VariantStatus.VERIFIED.value else None
        )
        mileage = case.mileage_km if case.mileage_km is not None else vehicle.mileage_km
        return CaseFacts(
            case=case,
            vehicle=vehicle,
            variant=variant,
            symptoms=tuple(self._cases.symptoms(case.id)),
            mileage_km=mileage,
            labels=tuple(self._repo.case_labels(case.id)),
            outcomes=tuple(self._repo.case_outcomes(case.id)),
        )

    def verified_mechanic(self, mechanic: Mechanic | None) -> bool:
        if mechanic is None or mechanic.verification_status != VerificationStatus.VERIFIED.value:
            return False
        user = self._repo.user(mechanic.user_id)
        return user is not None and is_active(user) and user.has_role(RoleName.MECHANIC)

    def labeler_eligible(
        self, label: LabelRecord, case: DiagnosticCase, outcome: RepairOutcome
    ) -> bool:
        if label.labeled_by_user_id == case.owner_user_id:
            return False
        if label.labeler_kind == LabelerKind.EXPERT.value:
            return is_expert(self._repo.user(label.labeled_by_user_id))
        if label.labeler_kind == LabelerKind.MECHANIC.value:
            mechanic = self._mechanics.for_user(label.labeled_by_user_id)
            return (
                mechanic is not None
                and mechanic.id == outcome.mechanic_id
                and self.verified_mechanic(mechanic)
            )
        return False

    def _reviewer_eligible(self, label: LabelRecord, case: DiagnosticCase) -> bool:
        reviewer_id = label.reviewed_by_user_id
        if reviewer_id is None or label.reviewed_at is None:
            return False
        if reviewer_id in {label.labeled_by_user_id, case.owner_user_id}:
            return False
        return is_expert(self._repo.user(reviewer_id))

    def check(self, case: DiagnosticCase) -> QualityResult:
        """Evaluate the case for export."""
        facts = self.facts(case)
        active = [label for label in facts.labels if label.label_status in ACTIVE_LABELS]
        if not active:
            return QualityResult(facts, ("no_active_label",))
        verified = [label for label in active if label.label_status == LabelStatus.VERIFIED.value]
        candidate = verified[-1] if verified else active[-1]
        issues = list(self.inspect(facts, candidate))
        if not verified:
            issues.insert(0, "label_not_verified")
        elif not self._reviewer_eligible(candidate, case):
            issues.append("reviewer_not_eligible")
        outcome = self._repo.outcome(candidate.repair_outcome_id)
        assignment = self._repo.assignment(outcome.assignment_id) if outcome else None
        return QualityResult(
            facts,
            tuple(dict.fromkeys(issues)),
            candidate,
            outcome,
            assignment,
            self.live_fault(candidate.confirmed_fault_id),
        )

    def inspect(self, facts: CaseFacts, label: LabelRecord) -> tuple[str, ...]:
        """Completeness, contradiction and consistency issues of one label."""
        case = facts.case
        issues: list[str] = []

        # Completeness
        if facts.variant is None:
            issues.append("missing_variant")
        if facts.mileage_km is None:
            issues.append("missing_mileage")
        if not facts.symptoms and not case.warning_lights:
            issues.append("missing_symptoms")
        if label.verification_method not in {m.value for m in VerificationMethod}:
            issues.append("missing_verification_method")
        outcome = next((o for o in facts.outcomes if o.id == label.repair_outcome_id), None)
        if outcome is None:
            issues.append("missing_repair_outcome")
            return tuple(issues)
        if not outcome.diagnosis_summary.strip() or not outcome.work_summary.strip():
            issues.append("missing_repair_summary")
        if not outcome.resolved:
            issues.append("repair_not_resolved")
        if not outcome.customer_confirmed and outcome.customer_disputed_at is None:
            issues.append("missing_customer_confirmation")

        # Contradiction
        others = [
            other
            for other in facts.labels
            if other.id != label.id and other.label_status in ACTIVE_LABELS
        ]
        if label.label_status == LabelStatus.DISPUTED.value or any(
            other.label_status == LabelStatus.DISPUTED.value for other in others
        ):
            issues.append("disputed_label")
        if any(other.confirmed_fault_id != label.confirmed_fault_id for other in others):
            issues.append("conflicting_labels")
        if any(o.customer_disputed_at is not None for o in facts.outcomes):
            issues.append("customer_disputed_outcome")

        # Consistency
        if facts.vehicle.owner_user_id != case.owner_user_id:
            issues.append("owner_mismatch")
        if outcome.confirmed_fault_id not in {None, label.confirmed_fault_id}:
            issues.append("outcome_fault_mismatch")
        if label.verification_method == VerificationMethod.PART_REPLACEMENT.value and not (
            outcome.parts_json
        ):
            issues.append("part_replacement_without_parts")
        if any(s.symptom_code not in self._symptom_codes for s in facts.symptoms) or any(
            code not in self._light_codes for code in case.warning_lights
        ):
            issues.append("unknown_symptom_code")
        if not self.labeler_eligible(label, case, outcome):
            issues.append("labeler_not_eligible")
        mechanic = self._mechanics.mechanic(outcome.mechanic_id)
        if not self.verified_mechanic(mechanic):
            issues.append("mechanic_not_verified")
        assignment = self._repo.assignment(outcome.assignment_id)
        if (
            assignment is None
            or assignment.case_id != case.id
            or assignment.mechanic_id != outcome.mechanic_id
        ):
            issues.append("assignment_mismatch")
        elif self._services.listed_branch(assignment.branch_id) is None:
            issues.append("branch_not_active")
        version = self.live_fault(label.confirmed_fault_id)
        if version is None:
            issues.append("fault_not_published")
        elif facts.variant is not None and not any(
            scope_reasons(scope, facts.variant) is not None
            for scope in version.content_json.get("scopes", [])
        ):
            issues.append("fault_out_of_scope")
        return tuple(issues)
