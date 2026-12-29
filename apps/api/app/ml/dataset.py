"""Schema of one exported training record. Only these fields can be exported."""

import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import (
    ConfidenceBand,
    FaultSeverity,
    FeedbackAuthor,
    FeedbackVerdict,
    LabelerKind,
    VerificationMethod,
)
from app.schemas.diagnostic import Condition, Onset
from app.triage.rules import Code, SymptomSeverity, TriageLevel

SCHEMA_VERSION = "1"
Pseudonym = Annotated[str, StringConstraints(pattern=r"^[a-z]+_[a-p]{32}$")]
CatalogText = Annotated[str, StringConstraints(min_length=1, max_length=100)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class VariantFeatures(_Model):
    variant_key: str
    make: CatalogText
    model: CatalogText
    model_year: int
    generation: CatalogText | None
    body_type: CatalogText | None
    engine_code: CatalogText | None
    engine_displacement: int | None
    fuel_type: CatalogText | None
    transmission: CatalogText | None
    market: CatalogText | None


class SymptomFeature(_Model):
    code: Code
    severity: SymptomSeverity
    when: Condition | None
    onset: Onset | None


class SuggestionFeature(_Model):
    fault_id: uuid.UUID
    rank: int
    confidence_band: ConfidenceBand
    feedback: dict[FeedbackAuthor, FeedbackVerdict]


class BaselineRun(_Model):
    engine_version: str
    kb_version: str
    suggestions: tuple[SuggestionFeature, ...]


class TrainingRecord(_Model):
    schema_version: Literal["1"] = "1"
    case_ref: Pseudonym
    vehicle_ref: Pseudonym
    owner_ref: Pseudonym
    mechanic_refs: tuple[Pseudonym, ...] = Field(min_length=1)
    branch_refs: tuple[Pseudonym, ...] = Field(min_length=1)
    labeler_ref: Pseudonym
    labeler_kind: LabelerKind
    consent_policy_version: str
    variant: VariantFeatures
    mileage_bucket_km: int = Field(ge=0)
    triage_level: TriageLevel
    symptoms: tuple[SymptomFeature, ...]
    warning_lights: tuple[Code, ...]
    verification_method: VerificationMethod
    parts_count: int = Field(ge=0)
    confirmed_fault_id: uuid.UUID
    fault_revision: int
    fault_severity: FaultSeverity
    is_synthetic: bool
    baseline: BaselineRun | None
