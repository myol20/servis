"""Selects published knowledge entries whose scope covers the vehicle variant."""

from collections.abc import Iterable, Mapping
from typing import Any

from app.knowledge.gate import content_issues
from app.knowledge.matching import Reason, scope_reasons
from app.models import VehicleVariant
from app.models.enums import EvidenceLevel, ReviewStatus
from app.services.diagnosis.config import EngineConfig, VariantWeights
from app.services.diagnosis.normalizer import normalize_fault_code
from app.services.diagnosis.types import Candidate, KnowledgeEntry, Link, NormalizedCase
from app.triage.rules import RuleSet

SCOPE_ATTRIBUTES = (
    "variant_id",
    "engine_code",
    "generation",
    "body_type",
    "engine_displacement",
    "fuel_type",
    "transmission",
    "market",
)


def scope_points(scope: Mapping[str, Any], weights: VariantWeights) -> float:
    total = weights.model
    for name in SCOPE_ATTRIBUTES:
        if scope.get(name) is not None:
            total += getattr(weights, name)
    if scope.get("year_from") is not None or scope.get("year_to") is not None:
        total += weights.year_range
    return min(total, weights.max)


def is_exact_scope(scope: Mapping[str, Any], max_year_span: int) -> bool:
    if scope.get("variant_id") is not None:
        return True
    start, end = scope.get("year_from"), scope.get("year_to")
    return (
        scope.get("engine_code") is not None
        and start is not None
        and end is not None
        and end - start <= max_year_span
    )


class CandidateSelector:
    def __init__(self, rules: RuleSet, config: EngineConfig, *, allow_synthetic: bool) -> None:
        self._config = config
        self._allow_synthetic = allow_synthetic
        self._known = frozenset(s.code for s in rules.symptoms)
        self._critical = frozenset(
            s.code for s in rules.symptoms if s.category in rules.critical_categories
        )

    def _usable(self, entry: KnowledgeEntry) -> bool:
        if entry.status != ReviewStatus.PUBLISHED.value:
            return False
        return not content_issues(
            entry.content,
            allow_synthetic=self._allow_synthetic,
            known_symptoms=self._known,
            critical_symptoms=self._critical,
        )

    def _best_scope(
        self, scopes: Iterable[Mapping[str, Any]], variant: VehicleVariant
    ) -> tuple[Mapping[str, Any], list[Reason]] | None:
        best: tuple[tuple[bool, float], Mapping[str, Any], list[Reason]] | None = None
        for scope in scopes:
            reasons = scope_reasons(scope, variant)
            if reasons is None:
                continue
            rank = (
                is_exact_scope(scope, self._config.exact_scope.max_year_span),
                scope_points(scope, self._config.weights.variant),
            )
            if best is None or rank > best[0]:
                best = (rank, scope, reasons)
        return (best[1], best[2]) if best else None

    def in_scope(
        self, entries: Iterable[KnowledgeEntry], variant: VehicleVariant, case: NormalizedCase
    ) -> tuple[Candidate, ...]:
        """Every usable published entry covering ``variant``, matched or not."""
        observed = case.by_code
        found: list[Candidate] = []
        for entry in entries:
            if not self._usable(entry):
                continue
            content = entry.content
            coverage = self._best_scope(content["scopes"], variant)
            if coverage is None:
                continue
            scope, reasons = coverage
            links = tuple(
                sorted(
                    (
                        Link(
                            code=link["code"],
                            primary=bool(link.get("is_primary")),
                            when=(link.get("conditions") or {}).get("when"),
                        )
                        for link in content["symptoms"]
                    ),
                    key=lambda link: (not link.primary, link.code),
                )
            )
            codes = frozenset(
                c for raw in content.get("fault_codes", ()) if (c := normalize_fault_code(raw))
            )
            found.append(
                Candidate(
                    entry=entry,
                    scope=scope,
                    scope_reasons=tuple(reasons),
                    exact_scope=is_exact_scope(scope, self._config.exact_scope.max_year_span),
                    links=links,
                    matched=tuple(link for link in links if link.code in observed),
                    fault_codes=codes,
                    matched_codes=tuple(sorted(codes & case.fault_codes)),
                    warning_lights=frozenset(content.get("warning_lights", ())),
                    evidence=EvidenceLevel(content["evidence_level"]),
                )
            )
        found.sort(key=lambda c: c.key)
        return tuple(found)

    @staticmethod
    def matching(pool: Iterable[Candidate]) -> tuple[Candidate, ...]:
        return tuple(c for c in pool if c.matched or c.matched_codes)
