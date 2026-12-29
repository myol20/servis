"""Consent-filtered, pseudonymized export of verified labels."""

import hashlib
import json
import uuid
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.encryption import DecryptionError, FieldCipher, build_field_cipher
from app.ml.config import ReadinessConfig
from app.ml.dataset import (
    SCHEMA_VERSION,
    BaselineRun,
    SuggestionFeature,
    SymptomFeature,
    TrainingRecord,
    VariantFeatures,
)
from app.ml.privacy import KnownIdentifiers, PrivacyError, Pseudonymizer, letters, scan
from app.ml.quality import QualityGate, QualityResult
from app.models import ServiceBranch, User, Vehicle
from app.models.enums import AssignmentStatus, LabelerKind
from app.repositories.feedback import ML_POLICY_VERSION, FeedbackRepository
from app.repositories.mechanic import MechanicRepository
from app.services.audit import AuditAction, record_audit
from app.triage.rules import RuleSet, default_rules

INVOLVED = frozenset(
    {
        AssignmentStatus.ACCEPTED.value,
        AssignmentStatus.IN_PROGRESS.value,
        AssignmentStatus.COMPLETED.value,
    }
)


@dataclass(frozen=True)
class ExportResult:
    export_id: uuid.UUID
    records: tuple[TrainingRecord, ...]
    candidates: int
    exclusions: dict[str, int]

    def summary(self) -> dict[str, Any]:
        return {
            "export_id": str(self.export_id),
            "schema_version": SCHEMA_VERSION,
            "consent_policy_version": ML_POLICY_VERSION,
            "candidates": self.candidates,
            "exported": len(self.records),
            "exclusions": dict(sorted(self.exclusions.items())),
        }


def dump(record: TrainingRecord) -> dict[str, Any]:
    return record.model_dump(mode="json")


def write_jsonl(path: Path, records: Iterable[TrainingRecord]) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(dump(record), ensure_ascii=False, sort_keys=True) + "\n")


def read_jsonl(path: Path) -> list[TrainingRecord]:
    with path.open(encoding="utf-8") as handle:
        return [TrainingRecord.model_validate_json(line) for line in handle if line.strip()]


class DatasetExporter:
    def __init__(
        self,
        db: Session,
        settings: Settings,
        config: ReadinessConfig,
        rules: RuleSet | None = None,
        cipher: FieldCipher | None = None,
    ) -> None:
        self._db = db
        self._settings = settings
        self._config = config
        self._rules = rules or default_rules()
        self._pseudonyms = Pseudonymizer(settings.ml_export_salt.get_secret_value())
        self._cipher = cipher or build_field_cipher(settings)
        self._repo = FeedbackRepository(db)
        self._mechanics = MechanicRepository(db)

    def _identifier(self, vehicle: Vehicle, field: str, ciphertext: bytes | None) -> str | None:
        if ciphertext is None:
            return None
        try:
            return self._cipher.decrypt(ciphertext, f"vehicle:{vehicle.id}:{field}")
        except DecryptionError:
            # Without the plaintext the exact-match check cannot run; refuse the export.
            raise PrivacyError(["unreadable_vehicle_identifier"]) from None

    def _known(
        self, vehicle: Vehicle, users: Sequence[User], branches: Sequence[ServiceBranch]
    ) -> KnownIdentifiers:
        values: list[str | None] = [
            self._identifier(vehicle, "vin", vehicle.vin_encrypted),
            self._identifier(vehicle, "plate", vehicle.plate_encrypted),
            vehicle.nickname,
        ]
        for user in users:
            values += [user.name, user.email, user.phone]
        for branch in branches:
            values += [branch.name, branch.address, branch.phone]
        return KnownIdentifiers(values)

    def _baseline(self, case_id: uuid.UUID) -> BaselineRun | None:
        rows = self._repo.latest_suggestions(case_id)
        if not rows:
            return None
        feedback: dict[uuid.UUID, dict[str, str]] = {}
        for item in self._repo.case_feedback(case_id):
            feedback.setdefault(item.suggestion_id, {})[item.author_kind] = item.verdict
        return BaselineRun.model_validate(
            {
                "engine_version": rows[0].engine_version,
                "kb_version": rows[0].kb_version,
                "suggestions": [
                    SuggestionFeature.model_validate(
                        {
                            "fault_id": row.fault_id,
                            "rank": row.rank,
                            "confidence_band": row.confidence_band,
                            "feedback": feedback.get(row.id, {}),
                        }
                    )
                    for row in rows
                ],
            }
        )

    def _record(self, result: QualityResult) -> tuple[TrainingRecord, KnownIdentifiers]:
        facts, label, outcome, version = result.facts, result.label, result.outcome, result.version
        variant = facts.variant
        if label is None or outcome is None or version is None or variant is None:
            raise ValueError("record requires a passed quality result")
        if facts.mileage_km is None:
            raise ValueError("record requires mileage")
        case = facts.case
        ref = self._pseudonyms.ref

        assignments = [
            a
            for a in self._mechanics.case_assignments(case.id)
            if a.status in INVOLVED or a.id == outcome.assignment_id
        ]
        mechanic_ids = {a.mechanic_id for a in assignments} | {
            o.mechanic_id for o in facts.outcomes
        }
        branch_ids = {a.branch_id for a in assignments}
        user_ids = {case.owner_user_id, label.labeled_by_user_id}
        if label.reviewed_by_user_id is not None:
            user_ids.add(label.reviewed_by_user_id)
        for mechanic_id in mechanic_ids:
            mechanic = self._mechanics.mechanic(mechanic_id)
            if mechanic is not None:
                user_ids.add(mechanic.user_id)
        # A technical editor who is also a mechanic stays grouped with that mechanic.
        if label.labeler_kind == LabelerKind.EXPERT.value:
            linked = self._mechanics.for_user(label.labeled_by_user_id)
            if linked is not None:
                mechanic_ids.add(linked.id)
        users = [u for uid in user_ids if (u := self._db.get(User, uid)) is not None]
        branches = [b for bid in branch_ids if (b := self._db.get(ServiceBranch, bid)) is not None]

        bucket = self._config.export.mileage_bucket_km
        variant_digest = hashlib.sha256(f"{variant.model_id}:{variant.identity_key}".encode())
        record = TrainingRecord.model_validate(
            {
                "case_ref": ref("case", case.id),
                "vehicle_ref": ref("vehicle", facts.vehicle.id),
                "owner_ref": ref("owner", case.owner_user_id),
                "mechanic_refs": sorted(ref("mechanic", m) for m in mechanic_ids),
                "branch_refs": sorted(ref("branch", b) for b in branch_ids),
                "labeler_ref": ref("labeler", label.labeled_by_user_id),
                "labeler_kind": label.labeler_kind,
                "consent_policy_version": ML_POLICY_VERSION,
                "variant": VariantFeatures(
                    variant_key=f"variant_{letters(variant_digest.hexdigest()[:32])}",
                    make=variant.model.make.name,
                    model=variant.model.name,
                    model_year=variant.model_year,
                    generation=variant.generation,
                    body_type=variant.body_type,
                    engine_code=variant.engine_code,
                    engine_displacement=variant.engine_displacement,
                    fuel_type=variant.fuel_type,
                    transmission=variant.transmission,
                    market=variant.market,
                ),
                "mileage_bucket_km": facts.mileage_km // bucket * bucket,
                "triage_level": case.severity,
                "symptoms": [
                    SymptomFeature.model_validate(
                        {
                            "code": s.symptom_code,
                            "severity": s.severity,
                            "when": s.conditions_json.get("when"),
                            "onset": s.conditions_json.get("onset"),
                        }
                    )
                    for s in sorted(facts.symptoms, key=lambda s: s.symptom_code)
                ],
                "warning_lights": sorted(set(case.warning_lights)),
                "verification_method": label.verification_method,
                "parts_count": sum(int(p.get("quantity", 1)) for p in outcome.parts_json),
                "confirmed_fault_id": label.confirmed_fault_id,
                "fault_revision": version.revision,
                "fault_severity": version.content_json["severity"],
                "is_synthetic": bool(version.content_json.get("is_synthetic"))
                or any(b.company.is_synthetic for b in branches),
                "baseline": self._baseline(case.id),
            }
        )
        return record, self._known(facts.vehicle, users, branches)

    def build(self) -> ExportResult:
        export_id = uuid.uuid4()
        gate = QualityGate(self._db, self._rules, allow_synthetic=self._settings.is_development)
        cases = self._repo.labeled_cases()
        exclusions: Counter[str] = Counter()
        accepted: list[tuple[uuid.UUID, TrainingRecord]] = []
        try:
            for case in cases:
                if self._repo.ml_consent(case.owner_user_id) is None:
                    exclusions["no_ml_consent"] += 1
                    continue
                result = gate.check(case)
                if not result.passed:
                    exclusions.update(result.issues)
                    continue
                record, known = self._record(result)
                findings = scan(dump(record), known)
                if findings == {"known_identifier"}:
                    exclusions["personal_data_match"] += 1
                    continue
                if findings:
                    raise PrivacyError(findings)
                accepted.append((case.owner_user_id, record))
        except PrivacyError as error:
            record_audit(
                self._db,
                AuditAction.ML_EXPORT_BLOCKED,
                actor_user_id=None,
                entity_type="ml_dataset",
                entity_id=export_id,
                metadata={"findings": list(error.findings)},
            )
            self._db.commit()
            raise
        # Drop anyone who withdrew while the export was being assembled.
        records: list[TrainingRecord] = []
        for owner_id, record in accepted:
            if self._repo.ml_consent(owner_id) is None:
                exclusions["no_ml_consent"] += 1
            else:
                records.append(record)
        return ExportResult(
            export_id,
            tuple(sorted(records, key=lambda r: r.case_ref)),
            len(cases),
            dict(exclusions),
        )

    def audit(self, result: ExportResult, **extra: Any) -> None:
        record_audit(
            self._db,
            AuditAction.ML_DATASET_EXPORTED,
            actor_user_id=None,
            entity_type="ml_dataset",
            entity_id=result.export_id,
            metadata={
                **{k: v for k, v in result.summary().items() if k != "export_id"},
                "config_version": self._config.version,
                **extra,
            },
        )
        self._db.commit()
