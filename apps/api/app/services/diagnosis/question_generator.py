"""Generates a few questions that best separate the leading candidates."""

from collections import Counter
from collections.abc import Sequence

from app.services.diagnosis.config import MAX_QUESTIONS, EngineConfig
from app.services.diagnosis.normalizer import (
    CONDITION_Q,
    LIGHT_Q,
    SYMPTOM_Q,
    CaseNormalizer,
    question_id,
)
from app.services.diagnosis.types import (
    CONDITION_LABELS,
    NO,
    UNKNOWN,
    YES,
    Candidate,
    NormalizedCase,
    Question,
    QuestionOption,
)
from app.triage.rules import RuleSet

_BOOLEAN = (
    QuestionOption(YES, "Evet"),
    QuestionOption(NO, "Hayır"),
    QuestionOption(UNKNOWN, "Bilmiyorum"),
)


class QuestionGenerator:
    def __init__(self, rules: RuleSet, config: EngineConfig, normalizer: CaseNormalizer) -> None:
        self._limit = min(config.thresholds.max_questions, MAX_QUESTIONS)
        self._labels = normalizer.labels
        self._lights = normalizer.light_labels
        self._categories = normalizer.categories
        # Questions never ask about symptoms that would themselves block diagnosis.
        blocking = [r for r in rules.rules if rules.is_blocking(r.level)]
        self._askable = normalizer.specific - {code for r in blocking for code in r.symptoms}
        self._askable_lights = (
            frozenset(self._lights)
            - {code for r in blocking for code in r.warning_lights}
            - {"other"}
        )
        self._light_category = {
            light: r.category for r in rules.rules for light in r.warning_lights
        }

    def _symptom(self, code: str) -> Question:
        return Question(
            question_id(SYMPTOM_Q, code),
            f"Şu belirti de var mı: {self._labels[code]}?",
            _BOOLEAN,
        )

    def _light(self, code: str) -> Question:
        return Question(
            question_id(LIGHT_Q, code),
            f"Şu uyarı yanıyor mu: {self._lights[code]}?",
            _BOOLEAN,
        )

    def _condition(self, code: str) -> Question:
        # A fixed order keeps the expected answer from being hinted.
        options = tuple(QuestionOption(c, label) for c, label in CONDITION_LABELS.items())
        return Question(
            question_id(CONDITION_Q, code),
            f"'{self._labels[code]}' en çok ne zaman oluyor?",
            (*options, QuestionOption(UNKNOWN, "Bilmiyorum")),
        )

    def generate(
        self, candidates: Sequence[Candidate], case: NormalizedCase
    ) -> tuple[Question, ...]:
        if not candidates:
            return ()
        observed = case.by_code
        size = len(candidates)
        ranked: list[tuple[float, str, Question]] = []

        def split(count: int) -> float:
            # Prefer questions that divide the candidates evenly.
            return 1.0 if size == 1 else 1 - abs(size - 2 * count) / size

        conditions: dict[str, list[str]] = {}
        for candidate in candidates:
            for link in candidate.matched:
                if (
                    link.when in CONDITION_LABELS
                    and link.when != "always"
                    and observed[link.code].when is None
                ):
                    conditions.setdefault(link.code, []).append(link.when)
        for code, values in conditions.items():
            question = self._condition(code)
            ranked.append((2 + len(set(values)) / 10, question.id, question))

        focus = {self._categories[code] for code in observed}
        focus |= {self._light_category[c] for c in case.warning_lights if c in self._light_category}

        counts: Counter[str] = Counter()
        primary: set[str] = set()
        for candidate in candidates:
            for link in candidate.links:
                counts[link.code] += 1
                if link.primary:
                    primary.add(link.code)
        for code, count in counts.items():
            if code in observed or code not in self._askable:
                continue
            weight = split(count) + (0.5 if code in primary else 0)
            if self._categories[code] in focus:
                weight += 1
            question = self._symptom(code)
            ranked.append((weight, question.id, question))

        lights: Counter[str] = Counter(light for c in candidates for light in c.warning_lights)
        for light, count in lights.items():
            if light in case.warning_lights or light not in self._askable_lights:
                continue
            question = self._light(light)
            ranked.append((split(count) * 0.8, question.id, question))

        ranked.sort(key=lambda item: (-item[0], item[1]))
        open_questions = [q for _, qid, q in ranked if qid not in case.answered]
        return tuple(open_questions[: self._limit])
