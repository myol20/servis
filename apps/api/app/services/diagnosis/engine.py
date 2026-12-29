"""Deterministic, explainable first-diagnosis pipeline."""

from collections.abc import Callable
from dataclasses import replace

from app.models import VehicleVariant
from app.models.enums import ConfidenceBand
from app.services.diagnosis.candidate_selector import CandidateSelector
from app.services.diagnosis.config import EngineConfig
from app.services.diagnosis.contradiction_checker import ContradictionChecker
from app.services.diagnosis.explainer import DISCLAIMER, MESSAGES, REFERRAL, Explainer
from app.services.diagnosis.normalizer import CaseNormalizer
from app.services.diagnosis.question_generator import QuestionGenerator
from app.services.diagnosis.scorer import Scorer
from app.services.diagnosis.types import (
    DiagnosisInput,
    DiagnosisResult,
    KnowledgeSnapshot,
    Question,
    Status,
    Suggestion,
)
from app.triage import TriageEngine, TriageLevel, TriageResult, rank

_BAND_ORDER = {band: index for index, band in enumerate(ConfidenceBand)}


class DiagnosisEngine:
    def __init__(
        self, triage: TriageEngine, config: EngineConfig, *, allow_synthetic: bool
    ) -> None:
        self.triage = triage
        self.config = config
        self.version = config.engine_version
        rules = triage.rules
        self.normalizer = CaseNormalizer(triage, config)
        self.selector = CandidateSelector(rules, config, allow_synthetic=allow_synthetic)
        self.checker = ContradictionChecker(config, self.normalizer.labels)
        self.scorer = Scorer(
            config, self.checker, self.normalizer.labels, self.normalizer.light_labels
        )
        self.questions = QuestionGenerator(rules, config, self.normalizer)
        self.explainer = Explainer(rules)

    def _result(
        self,
        status: Status,
        safety: TriageResult,
        kb_version: str | None = None,
        suggestions: tuple[Suggestion, ...] = (),
        questions: tuple[Question, ...] = (),
    ) -> DiagnosisResult:
        referral = safety.support if status == "blocked" else REFERRAL
        return DiagnosisResult(
            status=status,
            message=MESSAGES[status],
            referral=referral,
            disclaimer=DISCLAIMER,
            safety=safety,
            engine_version=self.version,
            kb_version=kb_version,
            suggestions=suggestions,
            questions=questions,
        )

    def blocked(self, safety: TriageResult) -> DiagnosisResult | None:
        if self.triage.rules.is_blocking(safety.level):
            return self._result("blocked", safety)
        if not safety.diagnosis_allowed:
            return self._result("safety_questions_pending", safety)
        return None

    def evaluate(
        self,
        data: DiagnosisInput,
        variant: VehicleVariant | None,
        knowledge: Callable[[], KnowledgeSnapshot],
        *,
        stored_level: TriageLevel | None = None,
    ) -> DiagnosisResult:
        """``knowledge`` is only consulted once the safety gate has passed."""
        safety = self.triage.evaluate(self.normalizer.triage_input(data))
        rules = self.triage.rules
        if (
            stored_level is not None
            and rules.is_blocking(stored_level)
            and rank(stored_level) > rank(safety.level)
        ):
            # A blocking triage already shown to the user is never downgraded here.
            message = rules.messages[stored_level]
            safety = replace(
                safety,
                level=stored_level,
                title=message.title,
                message=message.message,
                drive_advice=message.drive_advice,
                safe_stop=message.safe_stop,
                support=message.support,
                emergency_call=message.emergency_call,
                follow_up_questions=(),
                safe_checks=(),
                diagnosis_allowed=False,
            )
        if (gate := self.blocked(safety)) is not None:
            return gate

        case = self.normalizer.normalize(data)
        if variant is None:
            return self._result("missing_variant", safety)

        snapshot = knowledge()
        kb = snapshot.kb_version
        pool = self.selector.in_scope(snapshot.entries, variant, case)
        if not pool:
            return self._result("no_knowledge", safety, kb)
        if not case.has_signal:
            return self._result(
                "insufficient_data", safety, kb, questions=self.questions.generate(pool, case)
            )

        candidates = self.selector.matching(pool)
        if not candidates:
            return self._result("no_knowledge", safety, kb)

        scored = self.scorer.score_all(candidates, case, pool)
        verdict = self.checker.check(scored)
        thresholds = self.config.thresholds
        ranked = sorted(
            verdict.accepted,
            key=lambda pair: (-pair[0].score, -_BAND_ORDER[pair[1]], *pair[0].candidate.key),
        )[: thresholds.max_suggestions]

        if not ranked:
            if verdict.insufficient:
                pending = [s.candidate for s in verdict.insufficient]
                return self._result(
                    "insufficient_data",
                    safety,
                    kb,
                    questions=self.questions.generate(pending, case),
                )
            return self._result("inconclusive", safety, kb)

        suggestions = tuple(
            self.explainer.explain(index, item, band)
            for index, (item, band) in enumerate(ranked, start=1)
        )
        top, band = ranked[0]
        close = len(ranked) > 1 and top.score - ranked[1][0].score < thresholds.close_call_margin
        questions: tuple[Question, ...] = ()
        observed = case.by_code
        missing_condition = any(
            link.when not in (None, "always") and observed[link.code].when is None
            for item, _ in ranked
            for link in item.candidate.matched
        )
        if band is ConfidenceBand.LOW or close or missing_condition or verdict.insufficient:
            focus = [item.candidate for item, _ in ranked]
            focus += [item.candidate for item in verdict.insufficient]
            questions = self.questions.generate(focus, case)
        return self._result("evaluated", safety, kb, suggestions, questions)
