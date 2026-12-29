"""Finds contradictions and decides which candidates are sufficient."""

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.models.enums import ConfidenceBand, EvidenceLevel, FaultSeverity
from app.services.diagnosis.config import EngineConfig
from app.services.diagnosis.types import (
    CONDITION_LABELS,
    Candidate,
    Contradiction,
    NormalizedCase,
    ScoredCandidate,
)
from app.triage.normalize import fold

_SEVERITY = tuple(level.value for level in FaultSeverity)
_EVIDENCE = tuple(EvidenceLevel)


def mileage_outside(content: Mapping[str, Any], mileage: int | None) -> bool:
    if mileage is None:
        return False
    low, high = content.get("mileage_min_km"), content.get("mileage_max_km")
    return (low is not None and mileage < low) or (high is not None and mileage > high)


def condition_conflict(expected: str | None, actual: str | None) -> bool:
    if expected is None or actual is None or "always" in (expected, actual):
        return False
    return expected != actual


def _disjoint_mileage(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    a_low, a_high = a.get("mileage_min_km"), a.get("mileage_max_km")
    b_low, b_high = b.get("mileage_min_km"), b.get("mileage_max_km")
    return (a_high is not None and b_low is not None and a_high < b_low) or (
        b_high is not None and a_low is not None and b_high < a_low
    )


def _source_keys(candidate: Candidate) -> set[str]:
    return {
        fold(str(s.get("source_url") or s.get("document_reference") or s["source_name"]))
        for s in candidate.content["sources"]
    }


@dataclass(frozen=True)
class Verdict:
    accepted: tuple[tuple[ScoredCandidate, ConfidenceBand], ...]
    insufficient: tuple[ScoredCandidate, ...]
    withheld: tuple[ScoredCandidate, ...]


class ContradictionChecker:
    def __init__(self, config: EngineConfig, labels: Mapping[str, str]) -> None:
        self._config = config
        self._labels = labels

    def input_contradictions(
        self, candidate: Candidate, case: NormalizedCase
    ) -> tuple[Contradiction, ...]:
        observed = case.by_code
        found: list[Contradiction] = []
        for link in candidate.matched:
            actual = observed[link.code].when
            if link.when and actual and condition_conflict(link.when, actual):
                label = self._labels.get(link.code, link.code)
                found.append(
                    Contradiction(
                        f"contradiction.condition.{link.code}",
                        f"{label}: kayıtta '{CONDITION_LABELS.get(link.when, link.when)}', "
                        f"bildiriminizde '{CONDITION_LABELS[actual]}'",
                    )
                )
        if mileage_outside(candidate.content, case.mileage_km):
            found.append(
                Contradiction(
                    "contradiction.mileage", "Aracın kilometresi kayıttaki aralığın dışında"
                )
            )
        if case.fault_codes and candidate.fault_codes and not candidate.matched_codes:
            found.append(
                Contradiction(
                    "contradiction.fault_code", "Girilen arıza kodu kayıttaki kodlarla uyuşmuyor"
                )
            )
        for link in candidate.links:
            if link.primary and link.code in case.denied_symptoms:
                label = self._labels.get(link.code, link.code)
                found.append(
                    Contradiction(
                        f"contradiction.denied.{link.code}",
                        f"Kaydın birincil belirtisi bulunmuyor: {label}",
                    )
                )
        return tuple(found)

    def _source_conflict(self, a: Candidate, b: Candidate) -> Contradiction | None:
        if a.entry.fault_id == b.entry.fault_id or fold(a.title) != fold(b.title):
            return None
        if _source_keys(a) == _source_keys(b):
            return None
        rules = self._config.contradictions
        severity_gap = abs(
            _SEVERITY.index(a.content["severity"]) - _SEVERITY.index(b.content["severity"])
        )
        evidence_gap = abs(_EVIDENCE.index(a.evidence) - _EVIDENCE.index(b.evidence))
        other = {link.code: link for link in b.links}
        conditions = any(
            link.code in other and condition_conflict(link.when, other[link.code].when)
            for link in a.links
        )
        codes = bool(a.fault_codes and b.fault_codes and not a.fault_codes & b.fault_codes)
        if not (
            severity_gap
            or evidence_gap >= rules.evidence_gap
            or conditions
            or codes
            or _disjoint_mileage(a.content, b.content)
        ):
            return None
        return Contradiction(
            "contradiction.source",
            "Aynı nedeni anlatan başka bir kaynak farklı bilgi veriyor",
            severe=severity_gap >= rules.inconclusive_severity_gap,
        )

    def source_conflicts(self, pool: Sequence[Candidate]) -> dict[uuid.UUID, Contradiction]:
        found: dict[uuid.UUID, Contradiction] = {}
        groups: dict[str, list[Candidate]] = {}
        for candidate in pool:
            groups.setdefault(fold(candidate.title), []).append(candidate)
        for group in groups.values():
            for index, a in enumerate(group):
                for b in group[index + 1 :]:
                    conflict = self._source_conflict(a, b)
                    if conflict is None:
                        continue
                    for candidate in (a, b):
                        key = candidate.entry.fault_id
                        previous = found.get(key)
                        if previous is None or (conflict.severe and not previous.severe):
                            found[key] = conflict
        return found

    def sufficient(self, scored: ScoredCandidate) -> bool:
        candidate = scored.candidate
        thresholds = self._config.thresholds
        if scored.score < thresholds.min_score:
            return False
        if candidate.matched_codes or any(link.primary for link in candidate.matched):
            return True
        return len(candidate.matched) >= thresholds.min_secondary_symptoms

    def band(self, scored: ScoredCandidate) -> ConfidenceBand:
        candidate = scored.candidate
        thresholds = self._config.thresholds
        if scored.contradictions:
            return ConfidenceBand.LOW
        if (
            candidate.exact_scope
            and candidate.matched_codes
            and candidate.evidence is EvidenceLevel.HIGH
            and scored.score >= thresholds.high_score
        ):
            return ConfidenceBand.HIGH
        if candidate.evidence is not EvidenceLevel.LOW and scored.score >= thresholds.medium_score:
            return ConfidenceBand.MEDIUM
        return ConfidenceBand.LOW

    def check(self, scored: Sequence[ScoredCandidate]) -> Verdict:
        limit = self._config.contradictions.max_input_contradictions
        accepted: list[tuple[ScoredCandidate, ConfidenceBand]] = []
        insufficient: list[ScoredCandidate] = []
        withheld: list[ScoredCandidate] = []
        for item in scored:
            found = item.contradictions
            if (
                len(found) >= limit
                or any(c.severe for c in found)
                or (found and item.score < self._config.thresholds.min_score)
            ):
                withheld.append(item)
                continue
            if self.sufficient(item):
                accepted.append((item, self.band(item)))
            else:
                insufficient.append(item)
        return Verdict(tuple(accepted), tuple(insufficient), tuple(withheld))
