"""Builds the user-facing explanation of a ranked suggestion."""

import uuid

from app.knowledge.matching import Reason
from app.models.enums import ConfidenceBand, FaultSeverity, SourceType
from app.services.diagnosis.types import ScoredCandidate, SourceRef, Status, Suggestion
from app.triage.rules import RuleSet

DISCLAIMER = "Bu çıktı ön değerlendirmedir; kesin teşhis değildir."
REFERRAL = "Aracınızı bir ustaya veya servise kontrol ettirin."

MESSAGES: dict[Status, str] = {
    "blocked": "Güvenlik nedeniyle olası neden listelenmiyor. Güvenlik uyarılarını izleyin.",
    "safety_questions_pending": (
        "Olası nedenleri değerlendirmeden önce güvenlik sorularını yanıtlayın."
    ),
    "missing_variant": ("Araç varyantı doğrulanmadığı için olası neden değerlendirilemedi."),
    "insufficient_data": "Olası neden önermek için yeterli bilgi yok.",
    "no_knowledge": "Bu araç ve belirtiler için doğrulanmış bilgi bulunamadı.",
    "inconclusive": (
        "Bulunan bilgiler birbiriyle veya bildiriminizle çeliştiği için sonuç üretilmedi."
    ),
    "evaluated": "Yayımlanmış bilgi tabanında eşleşen olası nedenler sıralandı.",
}

BAND_TEXT = {
    ConfidenceBand.LOW: "Eşleşme sınırlı; güven düzeyi düşük.",
    ConfidenceBand.MEDIUM: "Birden fazla gösterge bu kayıtla örtüşüyor.",
    ConfidenceBand.HIGH: ("Kayıt bu varyanta özel, arıza kodu eşleşiyor ve kanıt düzeyi yüksek."),
}


class Explainer:
    def __init__(self, rules: RuleSet) -> None:
        self._critical = frozenset(
            s.code for s in rules.symptoms if s.category in rules.critical_categories
        )

    def explain(self, rank: int, scored: ScoredCandidate, band: ConfidenceBand) -> Suggestion:
        candidate = scored.candidate
        entry = candidate.entry
        content = candidate.content
        severity = str(content["severity"])
        critical = severity == FaultSeverity.CRITICAL or any(
            link.code in self._critical for link in candidate.links
        )
        sources = tuple(
            sorted(
                (
                    SourceRef(
                        id=uuid.UUID(str(s["id"])),
                        source_name=s["source_name"],
                        source_type=s["source_type"],
                        source_url=s.get("source_url"),
                        document_reference=s.get("document_reference"),
                        published_at=s["published_at"],
                    )
                    for s in content["sources"]
                ),
                key=lambda s: (
                    s.source_type == SourceType.FORUM_OR_SOCIAL,
                    s.source_name,
                    str(s.id),
                ),
            )
        )
        if critical:
            next_step = "Aracı kullanmadan önce bir usta veya servise kontrol ettirin."
        else:
            next_step = "Bu olası nedenin bir usta veya servis tarafından doğrulanması gerekir."
        return Suggestion(
            rank=rank,
            fault_id=entry.fault_id,
            knowledge_version_id=entry.knowledge_version_id,
            revision=entry.revision,
            title=candidate.title,
            description=str(content["description"]),
            severity=severity,
            evidence_level=candidate.evidence,
            is_synthetic=bool(content.get("is_synthetic")),
            confidence_band=band,
            explanation=BAND_TEXT[band],
            why_matched=scored.reasons,
            caveats=tuple(Reason(c.rule, c.text) for c in scored.contradictions),
            sources=sources,
            next_step=next_step,
            safe_user_actions=() if critical else tuple(content.get("safe_user_actions", ())),
            professional_actions=tuple(content.get("professional_actions", ())),
            published_at=entry.published_at,
        )
