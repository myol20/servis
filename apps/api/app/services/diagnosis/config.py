"""Loading and validation of the diagnosis engine configuration."""

import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.enums import EvidenceLevel
from app.triage.rules import Code

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "engine.yaml"
# Version of the engine implementation; combined with the configuration version.
IMPLEMENTATION_VERSION = "1.0.0"
MAX_QUESTIONS = 3

Points = Annotated[float, Field(ge=0, le=1000)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class VariantWeights(_Model):
    model: Points
    variant_id: Points
    engine_code: Points
    year_range: Points
    generation: Points
    body_type: Points
    engine_displacement: Points
    fuel_type: Points
    transmission: Points
    market: Points
    max: Points


class SymptomWeights(_Model):
    primary: Points
    secondary: Points
    inferred_factor: float = Field(ge=0, le=1)
    max: Points


class ConditionWeights(_Model):
    match: Points
    mileage_in_range: Points
    warning_light: Points
    max: Points


class FaultCodeWeights(_Model):
    match: Points


class Weights(_Model):
    variant: VariantWeights
    symptom: SymptomWeights
    condition: ConditionWeights
    fault_code: FaultCodeWeights
    evidence: dict[EvidenceLevel, Points]
    contradiction_penalty: Points

    @model_validator(mode="after")
    def _check(self) -> Self:
        if set(self.evidence) != set(EvidenceLevel):
            raise ValueError("every evidence level needs a weight")
        low, medium, high = (self.evidence[level] for level in EvidenceLevel)
        if not low <= medium <= high:
            raise ValueError("evidence weights must not decrease")
        return self


class Thresholds(_Model):
    min_score: float
    medium_score: float
    high_score: float
    min_secondary_symptoms: int = Field(ge=1, le=10)
    max_suggestions: int = Field(ge=1, le=10)
    max_questions: int = Field(ge=1, le=MAX_QUESTIONS)
    close_call_margin: Points

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not self.min_score <= self.medium_score <= self.high_score:
            raise ValueError("score thresholds must be ordered")
        return self


class ExactScope(_Model):
    max_year_span: int = Field(ge=0, le=10)


class ContradictionRules(_Model):
    inconclusive_severity_gap: int = Field(ge=1, le=3)
    evidence_gap: int = Field(ge=1, le=2)
    max_input_contradictions: int = Field(ge=1, le=10)


class Normalization(_Model):
    symptom_keywords: dict[Code, tuple[tuple[str, ...], ...]] = {}


class EngineConfig(_Model):
    version: Annotated[str, StringConstraints(pattern=r"^[0-9A-Za-z._-]{1,20}$")]
    weights: Weights
    thresholds: Thresholds
    exact_scope: ExactScope
    contradictions: ContradictionRules
    normalization: Normalization = Normalization()

    @property
    def engine_version(self) -> str:
        digest = hashlib.sha256(self.model_dump_json().encode()).hexdigest()[:8]
        return f"{IMPLEMENTATION_VERSION}+{self.version}.{digest}"


def load_config(path: Path = CONFIG_PATH) -> EngineConfig:
    with path.open(encoding="utf-8") as handle:
        return EngineConfig.model_validate(yaml.safe_load(handle))


@lru_cache(maxsize=1)
def default_config() -> EngineConfig:
    return load_config()
