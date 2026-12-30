"""Answers a free-text question about an owned vehicle.

The safety triage decides first and the knowledge base is read only after it passes. The
answer is composed locally from their results; the question text is neither stored nor logged.
"""

import logging
from dataclasses import asdict

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import User, Vehicle, VehicleVariant
from app.repositories.knowledge import KnowledgeRepository
from app.schemas.ask import AskRequest, AskResponse
from app.services.access import get_owned_or_404
from app.services.chronic import ChronicFaults
from app.services.diagnosis.engine import DiagnosisEngine
from app.services.diagnosis.normalizer import InvalidAnswerError
from app.services.diagnosis.service import cause_view, knowledge_snapshot, safety_view
from app.services.diagnosis.types import DiagnosisInput, DiagnosisResult
from app.services.knowledge import KnowledgeService
from app.triage import TriageInput, TriageLevel, rank

logger = logging.getLogger(__name__)

_FIXED_REPLIES: dict[str, tuple[str, ...]] = {
    "blocked": (
        "Burada duralım: anlattığınız belirti güvenliğinizi doğrudan ilgilendiriyor.",
        "Bu durumda olası neden saymam ve kendi başınıza kontrol önermem. Önce güvene geçin, "
        "aracı bir uzman görsün.",
    ),
    "safety_questions_pending": (
        "Nedenlere geçmeden önce güvenliğinizden emin olmam gerekiyor.",
        "Aşağıdaki soruyu yanıtlayın, kaldığımız yerden devam edelim.",
    ),
    "missing_variant": (
        "Aracınızın varyantı henüz doğrulanmamış; hangi motor ve şanzıman olduğunu bilmeden "
        "neden söylersem yanıltmış olurum.",
        "Araç profilinden varyantı tamamlayın, sonra yeniden sorun.",
    ),
    "insufficient_data": (
        "Bu kadarıyla sağlıklı bir şey söyleyemem.",
        "Belirtiyi, ne zaman olduğunu ve varsa arıza lambasını biraz daha anlatın.",
    ),
    "no_knowledge": (
        "Aracınıza ve bu belirtiye uyan onaylı bir kaydım yok. Tahmin yürütmek istemem.",
        "En doğrusu bir ustanın aracı yerinde görmesi.",
    ),
    "inconclusive": (
        "Eldeki kayıtlar birbiriyle ya da anlattıklarınızla çelişiyor; bu yüzden neden "
        "söylemiyorum.",
        "Aracı bir ustaya gösterin.",
    ),
}


def _vehicle_label(vehicle: Vehicle, variant: VehicleVariant | None) -> str:
    if variant is None:
        return vehicle.nickname or "Varyantı doğrulanmamış araç"
    label = f"{variant.model.make.name} {variant.model.name} {variant.model_year}"
    return f"{vehicle.nickname} ({label})" if vehicle.nickname else label


def _reply(label: str, result: DiagnosisResult, seen: bool) -> list[str]:
    if result.status != "evaluated":
        return list(_FIXED_REPLIES[result.status])
    top, *others = result.suggestions
    lines = [f"{label} için kayıtlara baktım. Anlattığınız en çok şu kayda uyuyor: {top.title}."]
    if seen:
        lines.append("Bu kayıt aracınızın geçmişinde de var, yani daha önce karşılaşılmış.")
    if others:
        lines.append(f"Uyan {len(others)} kayıt daha var, hepsini aşağıya sıraladım.")
    lines.append("Aracı görmeden kesin konuşmam; parça değiştirmeden önce kontrol ettirin.")
    return lines


def _next_step(result: DiagnosisResult) -> str:
    if result.status == "evaluated":
        return result.suggestions[0].next_step
    if result.status == "safety_questions_pending":
        return "Güvenlik sorusunu yanıtlayın. Emin değilseniz aracı kullanmadan destek alın."
    return result.referral


class AskService:
    def __init__(
        self,
        db: Session,
        engine: DiagnosisEngine,
        knowledge: KnowledgeService,
        chronic: ChronicFaults,
    ) -> None:
        self._engine = engine
        self._knowledge = knowledge
        self._chronic = chronic
        self._kb = KnowledgeRepository(db)

    def _input(self, vehicle: Vehicle, data: AskRequest) -> DiagnosisInput:
        triage_answers: dict[str, str] = {}
        engine_answers: dict[str, str] = {}
        questions = self._engine.triage.rules.questions
        for key, value in data.answers.items():
            if "." in key:
                engine_answers[key] = value
                continue
            question = questions.get(key)
            if question is None or value not in {option.id for option in question.options}:
                raise AppError("invalid_answer", "Ek soru yanıtı geçersiz.", 422)
            triage_answers[key] = value
        try:
            self._engine.normalizer.parse_answers(engine_answers)
        except InvalidAnswerError:
            raise AppError("invalid_answer", "Ek soru yanıtı geçersiz.", 422) from None
        return DiagnosisInput(
            # Earlier questions are included so that a critical symptom keeps blocking.
            triage=TriageInput(
                description=". ".join([*data.history, data.question]), answers=triage_answers
            ),
            conditions={},
            mileage_km=vehicle.mileage_km,
            fault_codes=(),
            answers=engine_answers,
        )

    def _strictest_level(self, data: AskRequest) -> TriageLevel:
        """The highest level any message reaches on its own, before the texts are joined."""
        triage = self._engine.triage
        return max(
            (
                triage.evaluate(TriageInput(description=text)).level
                for text in (*data.history, data.question)
            ),
            key=rank,
        )

    def ask(self, user: User, vehicle: Vehicle, data: AskRequest) -> AskResponse:
        get_owned_or_404(vehicle, user)
        variant = self._kb.variant(vehicle.variant_id) if vehicle.variant_id else None
        result = self._engine.evaluate(
            self._input(vehicle, data),
            variant,
            lambda: knowledge_snapshot(self._knowledge),
            stored_level=self._strictest_level(data),
        )
        blocked = result.status == "blocked"
        seen = self._chronic.seen_on_vehicle(vehicle.id) if result.suggestions else frozenset()
        label = _vehicle_label(vehicle, variant)
        safety = result.safety
        logger.info(
            "question_answered",
            extra={
                "status": result.status,
                "triage_level": safety.level.value,
                "match_count": len(result.suggestions),
                "engine_version": result.engine_version,
                "kb_version": result.kb_version,
            },
        )
        return AskResponse.model_validate(
            {
                "vehicle": {
                    "id": vehicle.id,
                    "label": label,
                    "mileage_km": vehicle.mileage_km,
                    "variant_verified": variant is not None,
                },
                "status": result.status,
                "answer_source": "local",
                "reply": _reply(
                    label,
                    result,
                    bool(result.suggestions) and result.suggestions[0].fault_id in seen,
                ),
                "next_step": _next_step(result),
                "safety": {
                    **safety_view(safety),
                    "safe_stop": list(safety.safe_stop),
                    "safe_checks": [] if blocked else list(safety.safe_checks),
                },
                "matches": [
                    {**cause_view(s), "seen_before": s.fault_id in seen} for s in result.suggestions
                ],
                "questions": []
                if blocked
                else [
                    *(asdict(q) for q in safety.follow_up_questions),
                    *(asdict(q) for q in result.questions),
                ],
                "disclaimer": result.disclaimer,
                "engine_version": result.engine_version,
                "kb_version": result.kb_version,
            }
        )
