import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import ConfidenceBand, EvidenceLevel, FaultSeverity, SourceType
from app.schemas.diagnostic import TriageReasonResponse
from app.schemas.knowledge import FaultCodes, MatchReasonResponse
from app.schemas.vehicle import StrictModel
from app.triage.rules import Code, TriageLevel

QuestionId = Annotated[
    str, StringConstraints(pattern=r"^(symptom|condition|light)\.[a-z0-9_]{1,64}$")
]

EvaluationStatus = Literal[
    "blocked",
    "safety_questions_pending",
    "missing_variant",
    "insufficient_data",
    "no_knowledge",
    "inconclusive",
    "evaluated",
]


class EvaluateRequest(StrictModel):
    fault_codes: FaultCodes = []
    answers: Annotated[dict[QuestionId, Code], Field(max_length=12)] = {}


class _Output(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SafetyResponse(_Output):
    level: TriageLevel
    rules_version: str
    title: str
    message: str
    drive_advice: str
    support: str
    emergency_call: str | None
    reasons: list[TriageReasonResponse]
    diagnosis_allowed: bool


class SuggestionSourceResponse(_Output):
    id: uuid.UUID
    source_name: str
    source_type: SourceType
    source_url: str | None
    document_reference: str | None
    published_at: date


class PossibleCauseResponse(_Output):
    rank: int
    fault_id: uuid.UUID
    knowledge_version_id: uuid.UUID
    revision: int
    title: str
    description: str
    severity: FaultSeverity
    evidence_level: EvidenceLevel
    is_synthetic: bool
    confidence_band: ConfidenceBand
    explanation: str
    why_matched: list[MatchReasonResponse]
    caveats: list[MatchReasonResponse]
    source_ids: list[uuid.UUID]
    sources: list[SuggestionSourceResponse]
    next_step: str
    safe_user_actions: list[str]
    professional_actions: list[str]
    published_at: datetime


class QuestionOptionResponse(_Output):
    id: str
    label: str


class QuestionResponse(_Output):
    id: str
    text: str
    options: list[QuestionOptionResponse]


class EvaluationResponse(_Output):
    case_id: uuid.UUID
    status: EvaluationStatus
    message: str
    referral: str
    safety: SafetyResponse
    possible_causes: list[PossibleCauseResponse]
    need_more_information: list[QuestionResponse]
    disclaimer: str
    engine_version: str
    kb_version: str | None
