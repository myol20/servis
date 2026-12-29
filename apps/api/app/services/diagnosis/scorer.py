"""Rule-based ranking score. Scores stay internal to the engine."""

from collections.abc import Mapping, Sequence

from app.knowledge.matching import Reason
from app.models.enums import EvidenceLevel
from app.services.diagnosis.candidate_selector import scope_points
from app.services.diagnosis.config import EngineConfig
from app.services.diagnosis.contradiction_checker import ContradictionChecker, mileage_outside
from app.services.diagnosis.types import (
    CONDITION_LABELS,
    Candidate,
    Contradiction,
    NormalizedCase,
    ScoredCandidate,
)

EVIDENCE_LABELS = {
    EvidenceLevel.LOW: "düşük",
    EvidenceLevel.MEDIUM: "orta",
    EvidenceLevel.HIGH: "yüksek",
}


class Scorer:
    def __init__(
        self,
        config: EngineConfig,
        checker: ContradictionChecker,
        labels: Mapping[str, str],
        light_labels: Mapping[str, str],
    ) -> None:
        self._weights = config.weights
        self._checker = checker
        self._labels = labels
        self._lights = light_labels

    def _symptoms(self, candidate: Candidate, case: NormalizedCase) -> tuple[float, list[Reason]]:
        weights = self._weights.symptom
        observed = case.by_code
        total = 0.0
        reasons = []
        for link in candidate.matched:
            symptom = observed[link.code]
            points = weights.primary if link.primary else weights.secondary
            total += points * (weights.inferred_factor if symptom.inferred else 1)
            kind = "Birincil belirti" if link.primary else "Belirti"
            label = self._labels.get(link.code, link.code)
            origin = " (açıklamanızdan)" if symptom.inferred else ""
            reasons.append(Reason(f"symptom.{link.code}", f"{kind} eşleşmesi: {label}{origin}"))
        return min(total, weights.max), reasons

    def _conditions(self, candidate: Candidate, case: NormalizedCase) -> tuple[float, list[Reason]]:
        weights = self._weights.condition
        observed = case.by_code
        total = 0.0
        reasons = []
        for link in candidate.matched:
            actual = observed[link.code].when
            if link.when is not None and link.when == actual and actual != "always":
                total += weights.match
                reasons.append(
                    Reason(
                        f"condition.{link.code}",
                        f"Koşul uyumu: {CONDITION_LABELS.get(actual, actual)}",
                    )
                )
        content = candidate.content
        bounded = content.get("mileage_min_km") is not None or (
            content.get("mileage_max_km") is not None
        )
        if (
            bounded
            and case.mileage_km is not None
            and not mileage_outside(content, case.mileage_km)
        ):
            total += weights.mileage_in_range
            reasons.append(Reason("condition.mileage", "Kilometre kayıttaki aralıkta"))
        for light in sorted(candidate.warning_lights & case.warning_lights):
            total += weights.warning_light
            reasons.append(
                Reason(f"warning_light.{light}", f"Uyarı lambası: {self._lights.get(light, light)}")
            )
        return min(total, weights.max), reasons

    def score(
        self,
        candidate: Candidate,
        case: NormalizedCase,
        source_conflict: Contradiction | None = None,
    ) -> ScoredCandidate:
        weights = self._weights
        reasons = list(candidate.scope_reasons)
        total = scope_points(candidate.scope, weights.variant)
        for part in (self._symptoms(candidate, case), self._conditions(candidate, case)):
            total += part[0]
            reasons.extend(part[1])
        if candidate.matched_codes:
            total += weights.fault_code.match
            reasons.append(
                Reason("fault_code", f"Arıza kodu eşleşmesi: {', '.join(candidate.matched_codes)}")
            )
        total += weights.evidence[candidate.evidence]
        reasons.append(
            Reason("evidence", f"Kaydın kanıt düzeyi: {EVIDENCE_LABELS[candidate.evidence]}")
        )
        contradictions = self._checker.input_contradictions(candidate, case)
        if source_conflict is not None:
            contradictions = (*contradictions, source_conflict)
        total -= weights.contradiction_penalty * len(contradictions)
        return ScoredCandidate(candidate, round(total, 3), tuple(reasons), contradictions)

    def score_all(
        self, candidates: Sequence[Candidate], case: NormalizedCase, pool: Sequence[Candidate]
    ) -> tuple[ScoredCandidate, ...]:
        conflicts = self._checker.source_conflicts(pool)
        scored = [self.score(c, case, conflicts.get(c.entry.fault_id)) for c in candidates]
        scored.sort(key=lambda s: (-s.score, *s.candidate.key))
        return tuple(scored)
