"""Pure, deterministic safety triage driven entirely by the rule set."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache

from app.triage.normalize import Normalizer
from app.triage.rules import (
    SEVERITY_ORDER,
    PatternSpec,
    RuleSet,
    RuleSpec,
    SymptomSeverity,
    TriageLevel,
    UncertaintySpec,
    default_rules,
    highest,
    rank,
)

UNCERTAIN_CATEGORY = "uncertain"


@dataclass(frozen=True)
class SymptomInput:
    code: str
    severity: SymptomSeverity = SymptomSeverity.MEDIUM


@dataclass(frozen=True)
class TriageInput:
    symptoms: tuple[SymptomInput, ...] = ()
    warning_lights: tuple[str, ...] = ()
    description: str | None = None
    answers: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class TriageReason:
    rule_id: str
    category: str
    level: TriageLevel
    text: str


@dataclass(frozen=True)
class FollowUpOption:
    id: str
    label: str


@dataclass(frozen=True)
class FollowUpQuestion:
    id: str
    text: str
    options: tuple[FollowUpOption, ...]


@dataclass(frozen=True)
class TriageResult:
    level: TriageLevel
    matched_rule_ids: tuple[str, ...]
    rules_version: str
    reasons: tuple[TriageReason, ...]
    title: str
    message: str
    drive_advice: str
    safe_stop: tuple[str, ...]
    support: str
    emergency_call: str | None
    follow_up_questions: tuple[FollowUpQuestion, ...]
    safe_checks: tuple[str, ...]
    diagnosis_allowed: bool


@dataclass(frozen=True)
class _Term:
    parts: tuple[tuple[str, bool], ...]

    def matches(self, tokens: tuple[str, ...], start: int) -> bool:
        if start + len(self.parts) > len(tokens):
            return False
        for offset, (part, prefix) in enumerate(self.parts):
            token = tokens[start + offset]
            if not (token.startswith(part) if prefix else token == part):
                return False
        return True


def _compile_term(normalizer: Normalizer, raw: str) -> _Term:
    parts: list[tuple[str, bool]] = []
    for word in raw.split():
        prefix = word.endswith("*")
        pieces = normalizer.term(word.rstrip("*"))
        for index, piece in enumerate(pieces):
            parts.append((piece, prefix and index == len(pieces) - 1))
    if not parts:
        raise ValueError(f"empty term {raw!r}")
    return _Term(tuple(parts))


def _pattern_matches(pattern: PatternSpec, hits: Mapping[str, tuple[int, ...]]) -> bool:
    groups = [hits[name] for name in pattern.all]
    if any(not group for group in groups):
        return False
    if len(groups) == 1:
        return True
    first, rest = groups[0], groups[1:]
    for anchor in first:
        used = {anchor}
        for group in rest:
            near = next(
                (pos for pos in group if pos not in used and abs(pos - anchor) <= pattern.window),
                None,
            )
            if near is None:
                break
            used.add(near)
        else:
            return True
    return False


@dataclass(frozen=True)
class _Match:
    rule_id: str
    category: str
    level: TriageLevel
    reason: str
    questions: tuple[str, ...] = ()
    safe_checks: tuple[str, ...] = ()


def _from_rule(rule: RuleSpec) -> _Match:
    return _Match(rule.id, rule.category, rule.level, rule.reason, rule.questions, rule.safe_checks)


def _from_uncertainty(spec: UncertaintySpec) -> _Match:
    return _Match(spec.id, UNCERTAIN_CATEGORY, spec.level, spec.reason, spec.questions)


class TriageEngine:
    def __init__(self, rules: RuleSet) -> None:
        self.rules = rules
        spec = rules.normalization
        self.normalizer = Normalizer.build(
            collapse_repeats_from=spec.collapse_repeats_from,
            aliases=spec.aliases,
            fuzzy_min_length=spec.fuzzy_min_length,
            fuzzy_stems=spec.fuzzy_stems,
            fuzzy_ignore=spec.fuzzy_ignore,
        )
        self._groups = tuple(rules.vocabulary)
        index: dict[str, list[tuple[str, _Term]]] = {}
        for name, terms in rules.vocabulary.items():
            for raw in terms:
                term = _compile_term(self.normalizer, raw)
                index.setdefault(term.parts[0][0][0], []).append((name, term))
        self._index = {key: tuple(value) for key, value in index.items()}
        self._symptoms = frozenset(s.code for s in rules.symptoms)
        self._lights = frozenset(w.code for w in rules.warning_lights)

    def _hits(self, tokens: tuple[str, ...]) -> dict[str, tuple[int, ...]]:
        found: dict[str, list[int]] = {name: [] for name in self._groups}
        for position, token in enumerate(tokens):
            for name, term in self._index.get(token[0], ()):
                positions = found[name]
                if positions and positions[-1] == position:
                    continue
                if term.matches(tokens, position):
                    positions.append(position)
        return {name: tuple(positions) for name, positions in found.items()}

    def evaluate(self, data: TriageInput) -> TriageResult:
        rules = self.rules
        symptoms = {s.code for s in data.symptoms}
        lights = set(data.warning_lights)
        unknown = bool(symptoms - self._symptoms or lights - self._lights)

        answered: set[str] = set()
        escalations: list[TriageLevel] = []
        for question_id, option_id in sorted(data.answers.items()):
            question = rules.questions.get(question_id)
            option = (
                next((o for o in question.options if o.id == option_id), None) if question else None
            )
            if option is None:
                unknown = True
                continue
            answered.add(question_id)
            if option.symptom:
                symptoms.add(option.symptom)
            if option.warning_light:
                lights.add(option.warning_light)
            if option.level is not None:
                escalations.append(option.level)

        tokens = self.normalizer.tokens(data.description or "")
        hits = self._hits(tokens) if tokens else {}
        severities = [SEVERITY_ORDER.index(s.severity) for s in data.symptoms]

        matched: list[RuleSpec] = []
        text_matched = False
        for rule in rules.rules:
            by_text = bool(tokens) and any(_pattern_matches(p, hits) for p in rule.text)
            text_matched = text_matched or by_text
            by_code = bool(symptoms.intersection(rule.symptoms)) or bool(
                lights.intersection(rule.warning_lights)
            )
            by_severity = rule.min_severity is not None and any(
                value >= SEVERITY_ORDER.index(rule.min_severity) for value in severities
            )
            if by_text or by_code or by_severity:
                matched.append(rule)

        categories = {rule.category for rule in matched}
        matches = [
            _from_rule(rule) for rule in matched if not categories.intersection(rule.superseded_by)
        ]

        uncertainty = rules.uncertainty
        if not data.symptoms and not data.warning_lights and not tokens:
            matches.append(_from_uncertainty(uncertainty.empty_input))
        if tokens and not text_matched:
            matches.append(_from_uncertainty(uncertainty.unrecognized_text))
        if unknown:
            matches.append(_from_uncertainty(uncertainty.unknown_code))
        if escalations:
            spec = uncertainty.answer_escalation
            matches.append(_Match(spec.id, UNCERTAIN_CATEGORY, highest(escalations), spec.reason))

        level = highest(match.level for match in matches)
        blocking = rules.is_blocking(level)
        matches.sort(key=lambda match: (-rank(match.level), match.rule_id))

        question_ids: list[str] = []
        for match in matches:
            for question_id in match.questions:
                if question_id not in answered and question_id not in question_ids:
                    question_ids.append(question_id)
        if blocking:
            question_ids = []

        checks: list[str] = []
        if not blocking and not question_ids:
            for match in matches:
                checks.extend(c for c in match.safe_checks if c not in checks)

        message = rules.messages[level]
        return TriageResult(
            level=level,
            matched_rule_ids=tuple(match.rule_id for match in matches),
            rules_version=rules.version,
            reasons=tuple(TriageReason(m.rule_id, m.category, m.level, m.reason) for m in matches),
            title=message.title,
            message=message.message,
            drive_advice=message.drive_advice,
            safe_stop=message.safe_stop,
            support=message.support,
            emergency_call=message.emergency_call,
            follow_up_questions=tuple(
                FollowUpQuestion(
                    qid,
                    rules.questions[qid].text,
                    tuple(FollowUpOption(o.id, o.label) for o in rules.questions[qid].options),
                )
                for qid in question_ids
            ),
            safe_checks=tuple(checks),
            diagnosis_allowed=not blocking and not question_ids,
        )


@lru_cache(maxsize=1)
def default_engine() -> TriageEngine:
    return TriageEngine(default_rules())


def triage(data: TriageInput, rules: RuleSet | None = None) -> TriageResult:
    """Classify ``data`` into a safety level. Same input and rules give the same result."""
    engine = default_engine() if rules is None else TriageEngine(rules)
    return engine.evaluate(data)


def run_after_triage[T](
    data: TriageInput, diagnose: Callable[[TriageInput], T], rules: RuleSet | None = None
) -> tuple[TriageResult, T | None]:
    """Run triage first; ``diagnose`` is called only when triage allows it."""
    result = triage(data, rules)
    if not result.diagnosis_allowed:
        return result, None
    return result, diagnose(data)
