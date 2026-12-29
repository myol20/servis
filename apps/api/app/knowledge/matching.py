"""Explainable candidate matching over published knowledge snapshots.

This selects candidates only. Ranking, confidence and safety gating belong to the
diagnosis engine.
"""

import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from app.models import KnowledgeVersion, VehicleVariant
from app.models.vehicle import catalog_key

Status = Literal["matched", "missing_input", "no_published_knowledge", "no_match"]

MESSAGES: dict[Status, str] = {
    "matched": "Kapsamı ve belirtileri eşleşen yayımlanmış kayıtlar bulundu.",
    "missing_input": "Eşleştirme için araç varyantı ve en az bir belirti gereklidir.",
    "no_published_knowledge": "Bilgi tabanında yayımlanmış ve onaylı kayıt bulunmuyor.",
    "no_match": "Bu araç varyantı ve belirtiler için doğrulanmış bilgi bulunamadı.",
}

_ATTRIBUTES = (
    ("generation", "Nesil"),
    ("body_type", "Kasa tipi"),
    ("engine_code", "Motor kodu"),
    ("engine_displacement", "Motor hacmi"),
    ("fuel_type", "Yakıt"),
    ("transmission", "Şanzıman"),
    ("market", "Pazar"),
)


@dataclass(frozen=True)
class Reason:
    rule: str
    text: str


@dataclass(frozen=True)
class Candidate:
    fault_id: uuid.UUID
    knowledge_version_id: uuid.UUID
    revision: int
    content: Mapping[str, Any]
    published_at: datetime
    matched_symptoms: tuple[str, ...]
    reasons: tuple[Reason, ...]


@dataclass(frozen=True)
class MatchResult:
    status: Status
    message: str
    candidates: tuple[Candidate, ...] = ()


def _same(expected: Any, actual: Any) -> bool:
    if actual is None:
        return False
    if isinstance(expected, str) and isinstance(actual, str):
        return catalog_key(expected) == catalog_key(actual)
    return bool(expected == actual)


def scope_reasons(scope: Mapping[str, Any], variant: VehicleVariant) -> list[Reason] | None:
    """Reasons why ``scope`` covers ``variant``, or None when it does not."""
    model = variant.model
    if str(scope["make_id"]) != str(model.make_id) or str(scope["model_id"]) != str(model.id):
        return None
    reasons = [Reason("scope.model", f"Marka/model eşleşmesi: {model.make.name} {model.name}")]
    if scope.get("variant_id") is not None:
        if str(scope["variant_id"]) != str(variant.id):
            return None
        reasons.append(Reason("scope.variant", "Kapsam bu araç varyantına özel tanımlı"))
    year_from, year_to = scope.get("year_from"), scope.get("year_to")
    if year_from is not None or year_to is not None:
        if (year_from is not None and variant.model_year < year_from) or (
            year_to is not None and variant.model_year > year_to
        ):
            return None
        span = f"{year_from or '…'}–{year_to or '…'}"
        reasons.append(Reason("scope.year", f"Model yılı {variant.model_year}, kapsam {span}"))
    for name, label in _ATTRIBUTES:
        expected = scope.get(name)
        if expected is None:
            continue
        if not _same(expected, getattr(variant, name)):
            return None
        reasons.append(Reason(f"scope.{name}", f"{label} eşleşmesi: {expected}"))
    return reasons


def _candidate(
    version: KnowledgeVersion,
    variant: VehicleVariant,
    symptoms: set[str],
    labels: Mapping[str, str],
) -> Candidate | None:
    content = version.content_json
    coverage = next(
        (r for scope in content["scopes"] if (r := scope_reasons(scope, variant)) is not None),
        None,
    )
    if coverage is None:
        return None
    matched = [link for link in content["symptoms"] if link["code"] in symptoms]
    if not matched:
        return None
    reasons = list(coverage)
    for link in matched:
        label = labels.get(link["code"], link["code"])
        kind = "Birincil belirti" if link["is_primary"] else "Belirti"
        reasons.append(Reason(f"symptom.{link['code']}", f"{kind} eşleşmesi: {label}"))
    return Candidate(
        fault_id=version.fault_id,
        knowledge_version_id=version.id,
        revision=version.revision,
        content=content,
        published_at=version.published_at,
        matched_symptoms=tuple(link["code"] for link in matched),
        reasons=tuple(reasons),
    )


def match(
    versions: Sequence[KnowledgeVersion],
    variant: VehicleVariant | None,
    symptoms: Iterable[str],
    labels: Mapping[str, str],
) -> MatchResult:
    wanted = set(symptoms)
    if variant is None or not wanted:
        return MatchResult("missing_input", MESSAGES["missing_input"])
    if not versions:
        return MatchResult("no_published_knowledge", MESSAGES["no_published_knowledge"])
    found = [c for v in versions if (c := _candidate(v, variant, wanted, labels)) is not None]
    if not found:
        return MatchResult("no_match", MESSAGES["no_match"])
    found.sort(key=lambda c: (-len(c.matched_symptoms), str(c.content["title"]), str(c.fault_id)))
    return MatchResult("matched", MESSAGES["matched"], tuple(found))
