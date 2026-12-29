"""Canonical, JSON-serialisable content of a fault revision."""

import hashlib
import json
from collections.abc import Iterable, Mapping
from typing import Any

from app.models import FaultKnowledge, FaultSymptomLink, FaultVariantScope, KnowledgeSource

SCOPE_FIELDS = (
    "make_id",
    "model_id",
    "variant_id",
    "year_from",
    "year_to",
    "generation",
    "body_type",
    "engine_code",
    "engine_displacement",
    "fuel_type",
    "transmission",
    "market",
)


def _scope(scope: FaultVariantScope) -> dict[str, Any]:
    values: dict[str, Any] = {name: getattr(scope, name) for name in SCOPE_FIELDS}
    for name in ("make_id", "model_id", "variant_id"):
        if values[name] is not None:
            values[name] = str(values[name])
    return values


def _source(source: KnowledgeSource) -> dict[str, Any]:
    return {
        "id": str(source.id),
        "source_name": source.source_name,
        "source_type": source.source_type,
        "source_url": source.source_url,
        "document_reference": source.document_reference,
        "published_at": source.published_at.isoformat(),
        "accessed_at": source.accessed_at.isoformat(),
        "license_notes": source.license_notes,
        "usage_scope": source.usage_scope,
        "market_match_verified": bool(source.market_match_verified),
    }


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def build_content(
    fault: FaultKnowledge,
    scopes: Iterable[FaultVariantScope],
    links: Iterable[FaultSymptomLink],
    sources: Iterable[KnowledgeSource],
) -> dict[str, Any]:
    return {
        "title": fault.title,
        "description": fault.description,
        "severity": fault.severity,
        "verification_steps": list(fault.verification_steps),
        "safe_user_actions": list(fault.safe_user_actions),
        "professional_actions": list(fault.professional_actions),
        "evidence_level": fault.evidence_level,
        "mileage_min_km": fault.mileage_min_km,
        "mileage_max_km": fault.mileage_max_km,
        "fault_codes": list(fault.fault_codes),
        "warning_lights": list(fault.warning_lights),
        "is_synthetic": bool(fault.is_synthetic),
        "scopes": sorted((_scope(s) for s in scopes), key=_canonical),
        "symptoms": sorted(
            (
                {
                    "code": link.symptom_code,
                    "is_primary": bool(link.is_primary),
                    "conditions": dict(link.conditions_json),
                }
                for link in links
            ),
            key=_canonical,
        ),
        "sources": sorted((_source(s) for s in sources), key=_canonical),
    }


def content_hash(content: Mapping[str, Any]) -> str:
    return hashlib.sha256(_canonical(content).encode()).hexdigest()
