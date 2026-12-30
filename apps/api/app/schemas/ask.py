import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.diagnosis import (
    EvaluationStatus,
    PossibleCauseResponse,
    QuestionResponse,
    SafetyResponse,
)
from app.schemas.vehicle import StrictModel
from app.triage.rules import Code

MAX_QUESTION = 500
# Earlier questions stay part of the safety check, so a conversation has a fixed length.
MAX_HISTORY = 9

QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION)
]
AnswerId = Annotated[
    str, StringConstraints(pattern=r"^((symptom|condition|light)\.)?[a-z0-9_]{1,64}$")
]


class AskRequest(StrictModel):
    question: QuestionText
    history: Annotated[list[QuestionText], Field(max_length=MAX_HISTORY)] = []
    answers: Annotated[dict[AnswerId, Code], Field(max_length=30)] = {}


class _Output(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AskVehicle(_Output):
    id: uuid.UUID
    label: str
    mileage_km: int | None
    variant_verified: bool


class AskSafety(SafetyResponse):
    safe_stop: list[str]
    safe_checks: list[str]


class AskMatch(PossibleCauseResponse):
    # The same fault is recorded in the history of this vehicle.
    seen_before: bool


class AskResponse(_Output):
    vehicle: AskVehicle
    status: EvaluationStatus
    # "local": composed from rules and the knowledge base; no person or external AI answers.
    answer_source: Literal["local"]
    reply: list[str]
    next_step: str
    safety: AskSafety
    matches: list[AskMatch]
    questions: list[QuestionResponse]
    disclaimer: str
    engine_version: str
    kb_version: str | None
