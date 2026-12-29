"""Turns case input into a canonical, order-independent form."""

import re
from collections.abc import Mapping

from app.services.diagnosis.config import EngineConfig
from app.services.diagnosis.types import (
    CONDITION_LABELS,
    NO,
    UNKNOWN,
    YES,
    DiagnosisInput,
    NormalizedCase,
    ObservedSymptom,
)
from app.triage import SymptomInput, TriageEngine, TriageInput
from app.triage.engine import UNCERTAIN_CATEGORY

SYMPTOM_Q, CONDITION_Q, LIGHT_Q = "symptom", "condition", "light"
BOOLEAN_OPTIONS = frozenset({YES, NO, UNKNOWN})
CONDITION_OPTIONS = frozenset({*CONDITION_LABELS, UNKNOWN})

_FAULT_CODE = re.compile(r"^[A-Z0-9-]{2,16}$")
_OBD_CODE = re.compile(r"(?<![A-Za-z0-9])([PCBUpcbu][0-3][0-9A-Fa-f]{3})(?![A-Za-z0-9])")


class InvalidAnswerError(ValueError):
    pass


def normalize_code(value: str) -> str:
    return value.strip().lower()


def normalize_fault_code(value: str) -> str | None:
    code = re.sub(r"\s+", "", value).upper()
    return code if _FAULT_CODE.match(code) else None


def question_id(kind: str, code: str) -> str:
    return f"{kind}.{code}"


class CaseNormalizer:
    def __init__(self, triage: TriageEngine, config: EngineConfig) -> None:
        self._triage = triage
        rules = triage.rules
        self.labels = {s.code: s.label for s in rules.symptoms}
        self.categories = {s.code: s.category for s in rules.symptoms}
        self.light_labels = {w.code: w.label for w in rules.warning_lights}
        self.specific = frozenset(
            s.code for s in rules.symptoms if s.category != UNCERTAIN_CATEGORY
        )
        keywords: list[tuple[str, tuple[tuple[str, ...], ...]]] = []
        for code, groups in sorted(config.normalization.symptom_keywords.items()):
            if code not in self.specific:
                raise ValueError(f"unknown symptom in engine config: {code}")
            compiled = tuple(
                tuple(part for word in group for part in triage.normalizer.term(word))
                for group in groups
            )
            if any(not group for group in compiled):
                raise ValueError(f"empty keyword group for {code}")
            keywords.append((code, compiled))
        self._keywords = tuple(keywords)

    def parse_answers(self, answers: Mapping[str, str]) -> dict[str, dict[str, str]]:
        parsed: dict[str, dict[str, str]] = {SYMPTOM_Q: {}, CONDITION_Q: {}, LIGHT_Q: {}}
        for key, value in sorted(answers.items()):
            kind, _, code = key.partition(".")
            valid = {
                SYMPTOM_Q: code in self.labels and value in BOOLEAN_OPTIONS,
                CONDITION_Q: code in self.labels and value in CONDITION_OPTIONS,
                LIGHT_Q: code in self.light_labels and value in BOOLEAN_OPTIONS,
            }.get(kind, False)
            if not valid:
                raise InvalidAnswerError(key)
            parsed[kind][code] = value
        return parsed

    def triage_input(self, data: DiagnosisInput) -> TriageInput:
        """Triage input extended with symptoms and lights confirmed by answers."""
        answers = self.parse_answers(data.answers)
        base = data.triage
        known = {s.code for s in base.symptoms}
        extra = tuple(
            SymptomInput(code)
            for code, value in answers[SYMPTOM_Q].items()
            if value == YES and code not in known
        )
        lights = tuple(
            code
            for code, value in answers[LIGHT_Q].items()
            if value == YES and code not in base.warning_lights
        )
        return TriageInput(
            symptoms=base.symptoms + extra,
            warning_lights=base.warning_lights + lights,
            description=base.description,
            answers=dict(base.answers),
        )

    def _inferred(self, description: str | None) -> list[str]:
        tokens = self._triage.normalizer.tokens(description or "")
        if not tokens:
            return []
        return [
            code
            for code, groups in self._keywords
            if any(all(any(t.startswith(stem) for t in tokens) for stem in g) for g in groups)
        ]

    def normalize(self, data: DiagnosisInput) -> NormalizedCase:
        answers = self.parse_answers(data.answers)
        base = self.triage_input(data)
        conditions = {normalize_code(k): v for k, v in data.conditions.items()}

        reported = {normalize_code(s.code) for s in base.symptoms}
        lights = {normalize_code(code) for code in base.warning_lights}
        for qid, option_id in sorted(base.answers.items()):
            question = self._triage.rules.questions.get(qid)
            option = (
                next((o for o in question.options if o.id == option_id), None) if question else None
            )
            if option is None:
                continue
            if option.symptom:
                reported.add(option.symptom)
            if option.warning_light:
                lights.add(option.warning_light)

        denied = frozenset(
            code for code, v in answers[SYMPTOM_Q].items() if v == NO and code not in reported
        )
        denied_lights = frozenset(
            code for code, v in answers[LIGHT_Q].items() if v == NO and code not in lights
        )
        inferred = set(self._inferred(base.description)) - reported - denied

        symptoms = []
        for code in sorted((reported | inferred) & self.specific):
            when = conditions.get(code)
            answered = answers[CONDITION_Q].get(code)
            if when is None and answered in CONDITION_LABELS:
                when = answered
            symptoms.append(
                ObservedSymptom(
                    code=code,
                    when=when if when in CONDITION_LABELS else None,
                    inferred=code in inferred,
                )
            )

        raw_codes = [*data.fault_codes, *_OBD_CODE.findall(base.description or "")]
        codes = frozenset(c for raw in raw_codes if (c := normalize_fault_code(raw)) is not None)
        return NormalizedCase(
            symptoms=tuple(symptoms),
            denied_symptoms=denied,
            warning_lights=frozenset(lights & self.light_labels.keys()),
            denied_lights=denied_lights,
            fault_codes=codes,
            mileage_km=data.mileage_km,
            answered=frozenset(data.answers),
        )
