"""Loading and validation of the versioned safety rule set."""

from collections.abc import Iterable
from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

RULES_PATH = Path(__file__).resolve().parents[2] / "rules" / "safety_rules.yaml"

REQUIRED_CRITICAL_CATEGORIES = frozenset(
    {
        "brakes",
        "steering",
        "tires",
        "fuel",
        "smoke_fire",
        "overheating",
        "oil_pressure",
        "hv_battery",
    }
)


class TriageLevel(StrEnum):
    NORMAL = "normal"
    CAUTION = "caution"
    URGENT = "urgent"
    EMERGENCY = "emergency"


LEVEL_ORDER = (TriageLevel.NORMAL, TriageLevel.CAUTION, TriageLevel.URGENT, TriageLevel.EMERGENCY)
ALWAYS_BLOCKING = frozenset({TriageLevel.URGENT, TriageLevel.EMERGENCY})


def rank(level: TriageLevel) -> int:
    return LEVEL_ORDER.index(level)


def highest(levels: Iterable[TriageLevel]) -> TriageLevel:
    return max(levels, key=rank, default=TriageLevel.NORMAL)


class SymptomSeverity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


SEVERITY_ORDER = (SymptomSeverity.LOW, SymptomSeverity.MEDIUM, SymptomSeverity.HIGH)

Code = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{1,64}$")]
RuleId = Annotated[str, StringConstraints(pattern=r"^[A-Z]{2,5}-\d{3}$")]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class NormalizationSpec(_Model):
    collapse_repeats_from: int = Field(default=3, ge=2, le=5)
    aliases: dict[str, str] = {}
    fuzzy_min_length: int = Field(default=6, ge=4)
    fuzzy_stems: tuple[str, ...] = ()
    fuzzy_ignore: tuple[str, ...] = ()


class SymptomSpec(_Model):
    code: Code
    category: Code
    label: Label


class WarningLightSpec(_Model):
    code: Code
    label: Label


class OptionSpec(_Model):
    id: Code
    label: Label
    symptom: Code | None = None
    warning_light: Code | None = None
    level: TriageLevel | None = None


class QuestionSpec(_Model):
    text: Label
    options: tuple[OptionSpec, ...] = Field(min_length=2)


class PatternSpec(_Model):
    all: tuple[str, ...] = Field(min_length=1)
    window: int = Field(default=6, ge=1, le=50)


class RuleSpec(_Model):
    id: RuleId
    category: Code
    level: TriageLevel
    reason: Label
    symptoms: tuple[Code, ...] = ()
    warning_lights: tuple[Code, ...] = ()
    text: tuple[PatternSpec, ...] = ()
    min_severity: SymptomSeverity | None = None
    questions: tuple[Code, ...] = ()
    superseded_by: tuple[Code, ...] = ()
    safe_checks: tuple[Label, ...] = ()

    @model_validator(mode="after")
    def _has_trigger(self) -> Self:
        if not (self.symptoms or self.warning_lights or self.text or self.min_severity):
            raise ValueError(f"{self.id} has no trigger")
        return self


class UncertaintySpec(_Model):
    id: RuleId
    level: TriageLevel
    reason: Label
    questions: tuple[Code, ...] = ()


class EscalationSpec(_Model):
    id: RuleId
    reason: Label


class UncertaintyRules(_Model):
    empty_input: UncertaintySpec
    unrecognized_text: UncertaintySpec
    unknown_code: UncertaintySpec
    answer_escalation: EscalationSpec


class MessageSpec(_Model):
    title: Label
    message: Label
    drive_advice: Label
    safe_stop: tuple[Label, ...] = ()
    support: Label
    emergency_call: Label | None = None


class RuleSet(_Model):
    version: Annotated[str, StringConstraints(pattern=r"^[0-9A-Za-z._-]{1,32}$")]
    review_status: str
    levels: tuple[TriageLevel, ...]
    blocking_levels: tuple[TriageLevel, ...]
    critical_categories: tuple[Code, ...]
    categories: dict[Code, Label]
    normalization: NormalizationSpec
    vocabulary: dict[str, tuple[str, ...]]
    symptoms: tuple[SymptomSpec, ...]
    warning_lights: tuple[WarningLightSpec, ...]
    questions: dict[Code, QuestionSpec]
    rules: tuple[RuleSpec, ...] = Field(min_length=1)
    uncertainty: UncertaintyRules
    messages: dict[TriageLevel, MessageSpec]

    def is_blocking(self, level: TriageLevel) -> bool:
        return level in ALWAYS_BLOCKING or level in self.blocking_levels

    @model_validator(mode="after")
    def _validate(self) -> Self:
        if self.levels != LEVEL_ORDER:
            raise ValueError("levels must be normal, caution, urgent, emergency")
        if not set(self.blocking_levels) >= ALWAYS_BLOCKING:
            raise ValueError("urgent and emergency must be blocking levels")
        if not set(self.critical_categories) >= REQUIRED_CRITICAL_CATEGORIES:
            raise ValueError("critical categories are incomplete")
        if set(self.messages) != set(LEVEL_ORDER):
            raise ValueError("every level needs a message")
        for level in ALWAYS_BLOCKING:
            message = self.messages[level]
            if not message.safe_stop or not message.emergency_call:
                raise ValueError(f"{level} message needs safe_stop and emergency_call")

        symptoms = {s.code: s for s in self.symptoms}
        lights = {w.code for w in self.warning_lights}
        if len(symptoms) != len(self.symptoms) or len(lights) != len(self.warning_lights):
            raise ValueError("duplicate symptom or warning light code")
        for symptom in self.symptoms:
            if symptom.category not in self.categories:
                raise ValueError(f"unknown category {symptom.category}")
        for question in self.questions.values():
            if len({o.id for o in question.options}) != len(question.options):
                raise ValueError("duplicate option id")
            for option in question.options:
                if option.symptom is not None and option.symptom not in symptoms:
                    raise ValueError(f"unknown symptom {option.symptom}")
                if option.warning_light is not None and option.warning_light not in lights:
                    raise ValueError(f"unknown warning light {option.warning_light}")

        u = self.uncertainty
        ids = [r.id for r in self.rules] + [
            u.empty_input.id,
            u.unrecognized_text.id,
            u.unknown_code.id,
            u.answer_escalation.id,
        ]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate rule id")
        for spec in (u.empty_input, u.unrecognized_text, u.unknown_code):
            if spec.level == TriageLevel.NORMAL:
                raise ValueError("uncertainty must raise the level above normal")
            self._check_questions(spec.questions)

        covered_symptoms: set[str] = set()
        covered_lights: set[str] = set()
        for rule in self.rules:
            if rule.category not in self.categories:
                raise ValueError(f"unknown category {rule.category}")
            if not set(rule.symptoms) <= symptoms.keys():
                raise ValueError(f"{rule.id} references an unknown symptom")
            if not set(rule.warning_lights) <= lights:
                raise ValueError(f"{rule.id} references an unknown warning light")
            for pattern in rule.text:
                if not set(pattern.all) <= self.vocabulary.keys():
                    raise ValueError(f"{rule.id} references unknown vocabulary")
            self._check_questions(rule.questions)
            if rule.category in self.critical_categories:
                if rule.level not in ALWAYS_BLOCKING:
                    raise ValueError(f"{rule.id} is critical but not urgent or emergency")
                if rule.superseded_by:
                    raise ValueError(f"{rule.id} is critical and cannot be superseded")
            if rule.safe_checks and self.is_blocking(rule.level):
                raise ValueError(f"{rule.id} cannot carry safe checks")
            covered_symptoms.update(rule.symptoms)
            covered_lights.update(rule.warning_lights)
        critical_symptoms = {
            code
            for r in self.rules
            if r.category in self.critical_categories
            for code in r.symptoms
        }
        for symptom in self.symptoms:
            if (
                symptom.category in self.critical_categories
                and symptom.code not in critical_symptoms
            ):
                raise ValueError(f"critical symptom {symptom.code} has no critical rule")
        if covered_symptoms != symptoms.keys() or covered_lights != lights:
            raise ValueError("every symptom and warning light needs a rule")
        for category in self.critical_categories:
            if not any(r.category == category and r.text for r in self.rules):
                raise ValueError(f"critical category {category} has no text rule")
        return self

    def _check_questions(self, ids: tuple[str, ...]) -> None:
        if not set(ids) <= self.questions.keys():
            raise ValueError("unknown question")


def load_rules(path: Path = RULES_PATH) -> RuleSet:
    with path.open(encoding="utf-8") as handle:
        return RuleSet.model_validate(yaml.safe_load(handle))


@lru_cache(maxsize=1)
def default_rules() -> RuleSet:
    return load_rules()
