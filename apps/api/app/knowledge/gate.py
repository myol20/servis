"""Publish gate for knowledge records (ADR-004)."""

import uuid
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any

from app.models.enums import EvidenceLevel, FaultSeverity, ReviewDecision, RoleName, SourceType
from app.models.knowledge import SYNTHETIC_PREFIX

EDITOR_ROLES = (RoleName.TECHNICAL_EDITOR, RoleName.PLATFORM_ADMIN)
REVIEWER_ROLES = (RoleName.TECHNICAL_EDITOR,)


@dataclass(frozen=True)
class GateIssue:
    code: str
    message: str


@dataclass(frozen=True)
class Approval:
    reviewer_id: uuid.UUID
    reviewer_roles: Collection[str]
    reviewer_active: bool
    decision: str
    content_hash: str


def _blank(value: Any) -> bool:
    return not isinstance(value, str) or not value.strip()


def is_synthetic_title(title: str) -> bool:
    return title.startswith(SYNTHETIC_PREFIX)


def _supports_publication(source: Mapping[str, Any]) -> bool:
    kind = source["source_type"]
    if kind == SourceType.FORUM_OR_SOCIAL:
        return False
    if kind == SourceType.PUBLIC_FOREIGN:
        return bool(source.get("market_match_verified"))
    return True


def _source_issues(sources: list[Mapping[str, Any]]) -> list[GateIssue]:
    if not sources:
        return [GateIssue("source_required", "Yayın için en az bir kaynak gereklidir.")]
    issues: list[GateIssue] = []
    if any(_blank(s.get("license_notes")) or _blank(s.get("usage_scope")) for s in sources):
        issues.append(
            GateIssue("license_required", "Her kaynağın lisans notu ve kullanım kapsamı olmalıdır.")
        )
    if any(_blank(s.get("source_url")) and _blank(s.get("document_reference")) for s in sources):
        issues.append(
            GateIssue(
                "source_reference_required",
                "Her kaynağın bağlantısı veya belge referansı olmalıdır.",
            )
        )
    if any(not s.get("published_at") or not s.get("accessed_at") for s in sources):
        issues.append(
            GateIssue("source_dates_required", "Her kaynağın yayın ve erişim tarihi olmalıdır.")
        )
    if all(s["source_type"] == SourceType.FORUM_OR_SOCIAL for s in sources):
        issues.append(
            GateIssue(
                "forum_only_source",
                "Forum veya sosyal medya içeriği tek başına yayımlanamaz.",
            )
        )
    elif not any(_supports_publication(s) for s in sources):
        issues.append(
            GateIssue(
                "foreign_source_unverified",
                "Yabancı kaynağın kapsamla eşleşmesi uzman tarafından doğrulanmalıdır.",
            )
        )
    return issues


def _synthetic_issues(content: Mapping[str, Any], allow_synthetic: bool) -> list[GateIssue]:
    synthetic_sources = [s["source_type"] == SourceType.SYNTHETIC for s in content["sources"]]
    prefixed = is_synthetic_title(content["title"])
    if not (content["is_synthetic"] or prefixed or any(synthetic_sources)):
        return []
    issues: list[GateIssue] = []
    if not allow_synthetic:
        issues.append(GateIssue("synthetic_not_allowed", "Sentetik kayıt bu ortamda yayımlanamaz."))
    if not content["is_synthetic"] or not prefixed:
        issues.append(
            GateIssue(
                "synthetic_marking_required",
                f"Sentetik kayıt işaretlenmeli ve başlığı '{SYNTHETIC_PREFIX}' ile başlamalıdır.",
            )
        )
    allowed = {SourceType.SYNTHETIC, SourceType.FORUM_OR_SOCIAL}
    if any(s["source_type"] not in allowed for s in content["sources"]):
        issues.append(
            GateIssue(
                "synthetic_source_mismatch",
                "Sentetik kayıt gerçek veri kaynaklarıyla birlikte kullanılamaz.",
            )
        )
    return issues


def content_issues(
    content: Mapping[str, Any],
    *,
    allow_synthetic: bool,
    known_symptoms: Collection[str],
    critical_symptoms: Collection[str],
) -> list[GateIssue]:
    issues = _source_issues(list(content["sources"]))
    if not content["scopes"]:
        issues.append(GateIssue("scope_required", "Yayın için varyant kapsamı tanımlanmalıdır."))
    codes = {link["code"] for link in content["symptoms"]}
    if not codes:
        issues.append(
            GateIssue("symptom_required", "Yayın için en az bir belirti bağlantısı gereklidir.")
        )
    elif not codes <= set(known_symptoms):
        issues.append(GateIssue("unknown_symptom", "Kayıtta katalogda olmayan bir belirti var."))
    if content.get("evidence_level") not in {level.value for level in EvidenceLevel}:
        issues.append(GateIssue("evidence_level_required", "Yayın için kanıt düzeyi atanmalıdır."))
    if not content["verification_steps"]:
        issues.append(
            GateIssue("verification_required", "Yayın için en az bir doğrulama adımı gereklidir.")
        )
    critical = content["severity"] == FaultSeverity.CRITICAL or bool(codes & set(critical_symptoms))
    if critical and content["safe_user_actions"]:
        issues.append(
            GateIssue(
                "critical_user_actions",
                "Kritik arıza kayıtlarında kullanıcıya yönelik işlem önerisi bulunamaz.",
            )
        )
    issues.extend(_synthetic_issues(content, allow_synthetic))
    return issues


def approval_issues(
    approval: Approval | None, authors: Collection[uuid.UUID], current_hash: str
) -> list[GateIssue]:
    if approval is None or approval.decision != ReviewDecision.APPROVED:
        return [GateIssue("approval_required", "Kayıt uzman onayından geçmemiştir.")]
    issues: list[GateIssue] = []
    if approval.reviewer_id in authors:
        issues.append(
            GateIssue("self_approval", "Kaydı oluşturan veya düzenleyen kişi onaylayamaz.")
        )
    if not approval.reviewer_active or not any(
        role.value in approval.reviewer_roles for role in REVIEWER_ROLES
    ):
        issues.append(
            GateIssue("reviewer_not_authorized", "Onaylayan kişi yetkili teknik editör değildir.")
        )
    if approval.content_hash != current_hash:
        issues.append(GateIssue("approval_stale", "Kayıt onaydan sonra değişmiş."))
    return issues
