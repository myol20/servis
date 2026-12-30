"""Runs the diagnosis engine for a stored case and records its suggestions."""

import logging
import uuid
from dataclasses import asdict
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import DiagnosticCase, DiagnosticSuggestion, User, Vehicle
from app.models.base import utcnow
from app.repositories.diagnostic import DiagnosticRepository
from app.repositories.knowledge import KnowledgeRepository
from app.repositories.resources import ResourceRepository
from app.schemas.diagnosis import EvaluateRequest, EvaluationResponse
from app.services.access import get_owned_or_404
from app.services.audit import AuditAction, record_audit
from app.services.diagnosis.engine import DiagnosisEngine
from app.services.diagnosis.normalizer import InvalidAnswerError
from app.services.diagnosis.types import (
    DiagnosisInput,
    DiagnosisResult,
    KnowledgeEntry,
    KnowledgeSnapshot,
    Suggestion,
)
from app.services.knowledge import KnowledgeService
from app.triage import (
    SymptomInput,
    SymptomSeverity,
    TriageInput,
    TriageLevel,
    TriageResult,
    rank,
)

logger = logging.getLogger(__name__)


def safety_view(safety: TriageResult) -> dict[str, Any]:
    return {
        "level": safety.level,
        "rules_version": safety.rules_version,
        "title": safety.title,
        "message": safety.message,
        "drive_advice": safety.drive_advice,
        "support": safety.support,
        "emergency_call": safety.emergency_call,
        "reasons": [asdict(r) for r in safety.reasons],
        "diagnosis_allowed": safety.diagnosis_allowed,
    }


def cause_view(suggestion: Suggestion) -> dict[str, Any]:
    return {**asdict(suggestion), "source_ids": [source.id for source in suggestion.sources]}


def knowledge_snapshot(knowledge: KnowledgeService) -> KnowledgeSnapshot:
    # Re-read when a release lands between the two queries.
    kb_version = knowledge.current_kb_version()
    versions = knowledge.live_versions()
    latest = knowledge.current_kb_version()
    if latest != kb_version:
        kb_version = latest
        versions = knowledge.live_versions()
    return KnowledgeSnapshot(kb_version, tuple(KnowledgeEntry.from_version(v) for v in versions))


def _response(case_id: uuid.UUID, result: DiagnosisResult) -> EvaluationResponse:
    return EvaluationResponse.model_validate(
        {
            "case_id": case_id,
            "status": result.status,
            "message": result.message,
            "referral": result.referral,
            "safety": safety_view(result.safety),
            "possible_causes": [cause_view(s) for s in result.suggestions],
            "need_more_information": [asdict(q) for q in result.questions],
            "disclaimer": result.disclaimer,
            "engine_version": result.engine_version,
            "kb_version": result.kb_version,
        }
    )


class EvaluationService:
    def __init__(self, db: Session, engine: DiagnosisEngine, knowledge: KnowledgeService) -> None:
        self._db = db
        self._engine = engine
        self._knowledge = knowledge
        self._cases = DiagnosticRepository(db)
        self._kb = KnowledgeRepository(db)

    def _input(self, case: DiagnosticCase, request: EvaluateRequest) -> DiagnosisInput:
        rows = self._cases.symptoms(case.id)
        return DiagnosisInput(
            triage=TriageInput(
                symptoms=tuple(
                    SymptomInput(r.symptom_code, SymptomSeverity(r.severity)) for r in rows
                ),
                warning_lights=tuple(case.warning_lights),
                description=case.description,
                answers=dict(case.triage_answers),
            ),
            conditions={
                r.symptom_code: r.conditions_json["when"]
                for r in rows
                if r.conditions_json.get("when")
            },
            mileage_km=case.mileage_km,
            fault_codes=tuple(request.fault_codes),
            answers=dict(request.answers),
        )

    def _stored_level(self, case: DiagnosticCase) -> TriageLevel:
        levels = [TriageLevel(case.severity)]
        record = self._cases.latest_triage(case.id)
        if record is not None:
            levels.append(TriageLevel(record.level))
        return max(levels, key=rank)

    def evaluate(
        self, user: User, case: DiagnosticCase, request: EvaluateRequest
    ) -> EvaluationResponse:
        get_owned_or_404(case, user)
        case = get_owned_or_404(self._cases.lock(case.id), user)
        vehicle = get_owned_or_404(ResourceRepository(self._db).get(Vehicle, case.vehicle_id), user)
        data = self._input(case, request)
        try:
            self._engine.normalizer.parse_answers(data.answers)
        except InvalidAnswerError:
            raise AppError("invalid_diagnosis_answer", "Ek soru yanıtı geçersiz.", 422) from None

        variant = self._kb.variant(vehicle.variant_id) if vehicle.variant_id else None
        result = self._engine.evaluate(
            data,
            variant,
            lambda: knowledge_snapshot(self._knowledge),
            stored_level=self._stored_level(case),
        )

        self._persist(case, result)
        summary = {
            "status": result.status,
            "suggestion_count": len(result.suggestions),
            "engine_version": result.engine_version,
            "kb_version": result.kb_version,
        }
        record_audit(
            self._db,
            AuditAction.CASE_EVALUATED,
            actor_user_id=user.id,
            entity_type="diagnostic_case",
            entity_id=case.id,
            metadata=summary,
        )
        self._db.commit()
        logger.info("case_evaluated", extra={"case_id": str(case.id), **summary})
        return _response(case.id, result)

    def _persist(self, case: DiagnosticCase, result: DiagnosisResult) -> None:
        if not result.suggestions:
            return
        if result.kb_version is None:
            raise RuntimeError("suggestions require a knowledge base version")
        evaluation_id = uuid.uuid4()
        created = utcnow()
        for s in result.suggestions:
            self._cases.add(
                DiagnosticSuggestion(
                    id=uuid.uuid4(),
                    case_id=case.id,
                    evaluation_id=evaluation_id,
                    fault_id=s.fault_id,
                    knowledge_version_id=s.knowledge_version_id,
                    rank=s.rank,
                    confidence_band=s.confidence_band.value,
                    explanation=s.explanation,
                    why_matched=[asdict(r) for r in s.why_matched],
                    engine_version=result.engine_version,
                    kb_version=result.kb_version,
                    created_at=created,
                )
            )
