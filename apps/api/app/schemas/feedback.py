import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictBool

from app.models.enums import (
    ConfidenceBand,
    FeedbackVerdict,
    LabelerKind,
    LabelStatus,
    VerificationMethod,
)
from app.schemas.diagnostic import SymptomResponse
from app.schemas.mechanic import RepairOutcomeResponse, SharedVehicle
from app.schemas.vehicle import StrictModel
from app.triage.rules import TriageLevel


class MlConsent(BaseModel):
    purpose: Literal["ml_training_data"]
    granted: bool
    granted_at: datetime | None
    policy_version: str


class MlConsentRequest(StrictModel):
    granted: StrictBool
    policy_version: str


class FeedbackInput(StrictModel):
    verdict: FeedbackVerdict


class SuggestionView(BaseModel):
    id: uuid.UUID
    evaluation_id: uuid.UUID
    fault_id: uuid.UUID
    title: str
    rank: int
    confidence_band: ConfidenceBand
    engine_version: str
    kb_version: str
    # The caller's own feedback.
    my_feedback: FeedbackVerdict | None


class LabelCreate(StrictModel):
    repair_outcome_id: uuid.UUID
    confirmed_fault_id: uuid.UUID
    verification_method: VerificationMethod


class LabelReview(StrictModel):
    decision: Literal["verify", "dispute", "reject"]


class LabelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_id: uuid.UUID
    repair_outcome_id: uuid.UUID
    confirmed_fault_id: uuid.UUID
    knowledge_version_id: uuid.UUID
    labeled_by_user_id: uuid.UUID
    labeler_kind: LabelerKind
    verification_method: VerificationMethod
    label_status: LabelStatus
    reviewed_by_user_id: uuid.UUID | None
    reviewed_at: datetime | None
    created_at: datetime


class LabelingCase(BaseModel):
    """Case facts shown to a technical editor; no identity, contact or location."""

    case_id: uuid.UUID
    severity: TriageLevel
    vehicle: SharedVehicle
    symptoms: list[SymptomResponse]
    warning_lights: list[str]
    outcomes: list[RepairOutcomeResponse]
    labels: list[LabelResponse]
    quality_issues: list[str]
