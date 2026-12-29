import uuid
from collections.abc import Iterable, Mapping
from datetime import timedelta
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, forbidden, not_found
from app.knowledge.content import build_content, content_hash
from app.knowledge.gate import (
    EDITOR_ROLES,
    REVIEWER_ROLES,
    Approval,
    GateIssue,
    approval_issues,
    content_issues,
    is_synthetic_title,
)
from app.knowledge.matching import match, scope_reasons
from app.models import (
    FaultKnowledge,
    FaultSymptomLink,
    FaultVariantScope,
    KbRelease,
    KnowledgeReview,
    KnowledgeSource,
    KnowledgeVersion,
    User,
    UserStatus,
)
from app.models.base import utcnow
from app.models.enums import (
    EvidenceLevel,
    FaultSeverity,
    ReleaseAction,
    ReviewDecision,
    ReviewStatus,
)
from app.repositories.knowledge import KnowledgeRepository
from app.repositories.vehicle import CatalogRepository
from app.schemas.knowledge import (
    FaultCreate,
    FaultResponse,
    FaultSummary,
    FaultUpdate,
    GateIssueResponse,
    GateResponse,
    MatchCandidateResponse,
    MatchReasonResponse,
    MatchRequest,
    MatchResponse,
    ReviewRequest,
    ScopePayload,
    ScopeResponse,
    SourcePayload,
    SourceResponse,
    SymptomLinkPayload,
    SymptomLinkResponse,
    VersionResponse,
)
from app.services.access import ensure_role
from app.services.audit import AuditAction, record_audit
from app.services.catalog import invalid
from app.triage.rules import RuleSet

_FIELDS = (
    "title",
    "description",
    "severity",
    "verification_steps",
    "safe_user_actions",
    "professional_actions",
    "evidence_level",
    "mileage_min_km",
    "mileage_max_km",
    "fault_codes",
    "warning_lights",
)


def _conflict(code: str, message: str) -> AppError:
    return AppError(code, message, 409)


def _raise_first(issues: list[GateIssue]) -> None:
    if issues:
        raise invalid(issues[0].code, issues[0].message)


def _authors(fault: FaultKnowledge) -> set[uuid.UUID]:
    return {fault.created_by_user_id, *(uuid.UUID(i) for i in fault.contributor_user_ids)}


def _add_contributor(fault: FaultKnowledge, actor: User) -> None:
    if str(actor.id) not in fault.contributor_user_ids:
        fault.contributor_user_ids = [*fault.contributor_user_ids, str(actor.id)]


class KnowledgeService:
    def __init__(self, db: Session, settings: Settings, rules: RuleSet) -> None:
        self._db = db
        self._repo = KnowledgeRepository(db)
        self._catalog = CatalogRepository(db)
        self._allow_synthetic = settings.environment in {"development", "test"}
        self._labels = {s.code: s.label for s in rules.symptoms}
        self._critical = {s.code for s in rules.symptoms if s.category in rules.critical_categories}
        self._lights = {w.code for w in rules.warning_lights}

    # Loading and presentation

    def _get(self, fault_id: uuid.UUID) -> FaultKnowledge:
        fault = self._repo.get(fault_id)
        if fault is None:
            raise not_found()
        return fault

    def _lock(self, fault_id: uuid.UUID) -> FaultKnowledge:
        fault = self._repo.lock(fault_id)
        if fault is None:
            raise not_found()
        return fault

    def _content(self, fault: FaultKnowledge) -> dict[str, Any]:
        return build_content(
            fault,
            self._repo.scopes(fault.id),
            self._repo.links(fault.id),
            self._repo.sources(fault.id),
        )

    def _present(self, fault: FaultKnowledge) -> FaultResponse:
        return FaultResponse(
            **FaultSummary.model_validate(fault).model_dump(),
            description=fault.description,
            verification_steps=fault.verification_steps,
            safe_user_actions=fault.safe_user_actions,
            professional_actions=fault.professional_actions,
            mileage_min_km=fault.mileage_min_km,
            mileage_max_km=fault.mileage_max_km,
            fault_codes=fault.fault_codes,
            warning_lights=fault.warning_lights,
            contributor_user_ids=[uuid.UUID(i) for i in fault.contributor_user_ids],
            submitted_at=fault.submitted_at,
            scopes=[ScopeResponse.model_validate(s) for s in self._repo.scopes(fault.id)],
            symptoms=[
                SymptomLinkResponse(
                    code=link.symptom_code,
                    label=self._labels.get(link.symptom_code, link.symptom_code),
                    is_primary=link.is_primary,
                    when=link.conditions_json.get("when"),
                )
                for link in self._repo.links(fault.id)
            ],
            sources=[SourceResponse.model_validate(s) for s in self._repo.sources(fault.id)],
        )

    def _audit(
        self,
        action: AuditAction,
        actor: User,
        fault: FaultKnowledge,
        metadata: Mapping[str, Any] | None = None,
    ) -> None:
        record_audit(
            self._db,
            action,
            actor_user_id=actor.id,
            entity_type="fault_knowledge",
            entity_id=fault.id,
            metadata={"revision": fault.revision, **(metadata or {})},
        )

    def _commit(self, fault: FaultKnowledge) -> FaultResponse:
        try:
            self._db.commit()
        except IntegrityError:
            self._db.rollback()
            raise _conflict(
                "knowledge_conflict", "Bilgi tabanı bu sırada değişti. Lütfen yeniden deneyin."
            ) from None
        return self._present(fault)

    # Validation and writing

    def _validate_scope(self, scope: ScopePayload) -> None:
        model = self._catalog.model(scope.model_id)
        if model is None:
            raise invalid("unknown_model", "Seçilen model katalogda bulunamadı.")
        if model.make_id != scope.make_id:
            raise invalid("model_make_mismatch", "Seçilen model bu markaya ait değil.")
        if scope.variant_id is not None:
            variant = self._catalog.variant(scope.variant_id)
            if variant is None or variant.model_id != model.id:
                raise invalid("unknown_variant", "Seçilen varyant bu modele ait değil.")

    def _validate_links(self, links: Iterable[SymptomLinkPayload]) -> None:
        if any(link.code not in self._labels for link in links):
            raise invalid("unknown_symptom", "Belirti katalogda bulunamadı.")

    def _validate_fault(self, fault: FaultKnowledge) -> None:
        low, high = fault.mileage_min_km, fault.mileage_max_km
        if low is not None and high is not None and low > high:
            raise invalid("invalid_mileage_range", "Kilometre aralığı geçersiz.")
        if not set(fault.warning_lights) <= self._lights:
            raise invalid("unknown_warning_light", "Uyarı lambası katalogda bulunamadı.")
        if fault.is_synthetic and not is_synthetic_title(fault.title):
            raise invalid(
                "synthetic_marking_required", "Sentetik kaydın başlığı 'SENTETİK' ile başlamalıdır."
            )
        if not fault.is_synthetic and is_synthetic_title(fault.title):
            raise invalid(
                "synthetic_marking_required",
                "'SENTETİK' ön eki yalnızca sentetik kayıtlarda kullanılabilir.",
            )

    def _replace_children(
        self,
        fault: FaultKnowledge,
        scopes: list[ScopePayload] | None,
        links: list[SymptomLinkPayload] | None,
        sources: list[SourcePayload] | None,
    ) -> None:
        for scope in scopes or []:
            self._validate_scope(scope)
        self._validate_links(links or [])
        if scopes is not None:
            for old_scope in self._repo.scopes(fault.id):
                self._repo.delete(old_scope)
        if links is not None:
            for old_link in self._repo.links(fault.id):
                self._repo.delete(old_link)
        if sources is not None:
            for old_source in self._repo.sources(fault.id):
                self._repo.delete(old_source)
        self._db.flush()

        now = utcnow()
        for index, scope in enumerate(scopes or []):
            self._repo.add(
                FaultVariantScope(
                    fault_id=fault.id,
                    created_at=now + timedelta(microseconds=index),
                    **scope.model_dump(),
                )
            )
        for link in links or []:
            self._repo.add(
                FaultSymptomLink(
                    fault_id=fault.id,
                    symptom_code=link.code,
                    is_primary=link.is_primary,
                    conditions_json={"when": link.when} if link.when else {},
                )
            )
        for index, source in enumerate(sources or []):
            values = source.model_dump()
            values["source_type"] = source.source_type.value
            self._repo.add(
                KnowledgeSource(
                    fault_id=fault.id, created_at=now + timedelta(microseconds=index), **values
                )
            )

    # CRUD

    def list_faults(
        self, actor: User, status: ReviewStatus | None, limit: int, offset: int
    ) -> tuple[list[FaultKnowledge], int]:
        ensure_role(actor, *EDITOR_ROLES)
        return self._repo.faults(status, limit, offset)

    def get(self, actor: User, fault_id: uuid.UUID) -> FaultResponse:
        ensure_role(actor, *EDITOR_ROLES)
        return self._present(self._get(fault_id))

    def create(self, actor: User, data: FaultCreate) -> FaultResponse:
        ensure_role(actor, *EDITOR_ROLES)
        values = data.model_dump(mode="json", include=set(_FIELDS))
        fault = FaultKnowledge(
            id=uuid.uuid4(),
            **values,
            is_synthetic=data.is_synthetic or is_synthetic_title(data.title),
            review_status=ReviewStatus.DRAFT.value,
            revision=1,
            created_by_user_id=actor.id,
            contributor_user_ids=[str(actor.id)],
        )
        self._validate_fault(fault)
        self._repo.add(fault)
        self._db.flush()
        self._replace_children(fault, data.scopes, data.symptoms, data.sources)
        self._audit(AuditAction.KNOWLEDGE_CREATED, actor, fault)
        return self._commit(fault)

    def update(self, actor: User, fault_id: uuid.UUID, data: FaultUpdate) -> FaultResponse:
        ensure_role(actor, *EDITOR_ROLES)
        fault = self._lock(fault_id)
        if fault.review_status in {ReviewStatus.PUBLISHED, ReviewStatus.DEPRECATED}:
            raise _conflict(
                "published_version_immutable",
                "Yayımlanmış sürüm değiştirilemez. Düzenlemek için yeni taslak açın.",
            )
        if fault.review_status != ReviewStatus.DRAFT:
            raise _conflict("not_editable", "Yalnızca taslak durumundaki kayıtlar düzenlenebilir.")
        changes = data.model_dump(mode="json", include=set(_FIELDS), exclude_unset=True)
        for name, value in changes.items():
            setattr(fault, name, value)
        self._validate_fault(fault)
        self._replace_children(fault, data.scopes, data.symptoms, data.sources)
        _add_contributor(fault, actor)
        fault.updated_at = utcnow()
        self._audit(
            AuditAction.KNOWLEDGE_UPDATED, actor, fault, {"fields": sorted(data.model_fields_set)}
        )
        return self._commit(fault)

    def delete(self, actor: User, fault_id: uuid.UUID) -> None:
        ensure_role(actor, *EDITOR_ROLES)
        fault = self._lock(fault_id)
        if self._repo.versions(fault.id):
            raise _conflict(
                "published_version_immutable",
                "Yayımlanmış geçmişi olan kayıt silinemez; kullanımdan kaldırabilirsiniz.",
            )
        if fault.review_status != ReviewStatus.DRAFT:
            raise _conflict("not_editable", "Yalnızca taslak durumundaki kayıtlar silinebilir.")
        self._audit(AuditAction.KNOWLEDGE_DELETED, actor, fault)
        self._repo.delete(fault)
        self._db.commit()

    # Gate

    def _content_issues(self, content: Mapping[str, Any]) -> list[GateIssue]:
        issues = content_issues(
            content,
            allow_synthetic=self._allow_synthetic,
            known_symptoms=self._labels.keys(),
            critical_symptoms=self._critical,
        )
        for scope in content["scopes"]:
            variants = self._repo.model_variants(uuid.UUID(scope["model_id"]))
            if not any(scope_reasons(scope, v) is not None for v in variants):
                issues.append(
                    GateIssue(
                        "scope_matches_no_variant",
                        "Varyant kapsamı katalogdaki hiçbir varyantla eşleşmiyor.",
                    )
                )
                break
        return issues

    def _approval(self, fault: FaultKnowledge) -> tuple[KnowledgeReview | None, Approval | None]:
        review = self._repo.latest_review(fault.id, fault.revision)
        if review is None:
            return None, None
        reviewer = self._repo.user(review.reviewer_user_id)
        return review, Approval(
            reviewer_id=review.reviewer_user_id,
            reviewer_roles=reviewer.roles if reviewer else frozenset(),
            reviewer_active=reviewer is not None and reviewer.status == UserStatus.ACTIVE,
            decision=review.decision,
            content_hash=review.content_hash,
        )

    def gate(self, actor: User, fault_id: uuid.UUID) -> GateResponse:
        ensure_role(actor, *EDITOR_ROLES)
        fault = self._get(fault_id)
        content = self._content(fault)
        _, approval = self._approval(fault)
        issues = self._content_issues(content) + approval_issues(
            approval, _authors(fault), content_hash(content)
        )
        status = ReviewStatus(fault.review_status)
        return GateResponse(
            fault_id=fault.id,
            review_status=status,
            publishable=status == ReviewStatus.APPROVED and not issues,
            issues=[GateIssueResponse(code=i.code, message=i.message) for i in issues],
        )

    # Workflow

    def _require(self, fault: FaultKnowledge, *allowed: ReviewStatus) -> None:
        if fault.review_status not in allowed:
            raise _conflict("invalid_transition", "Kayıt bu işlem için uygun durumda değil.")

    def submit_review(self, actor: User, fault_id: uuid.UUID) -> FaultResponse:
        ensure_role(actor, *EDITOR_ROLES)
        fault = self._lock(fault_id)
        self._require(fault, ReviewStatus.DRAFT)
        _raise_first(self._content_issues(self._content(fault)))
        fault.review_status = ReviewStatus.IN_REVIEW.value
        fault.submitted_at = utcnow()
        self._audit(AuditAction.KNOWLEDGE_SUBMITTED, actor, fault)
        return self._commit(fault)

    def review(self, actor: User, fault_id: uuid.UUID, data: ReviewRequest) -> FaultResponse:
        ensure_role(actor, *REVIEWER_ROLES)
        fault = self._lock(fault_id)
        if actor.id in _authors(fault):
            raise forbidden(
                "Kendi oluşturduğunuz veya düzenlediğiniz kaydı inceleyemezsiniz.",
                "self_approval",
            )
        self._require(fault, ReviewStatus.IN_REVIEW)
        content = self._content(fault)
        approved = data.decision == ReviewDecision.APPROVED
        if approved:
            _raise_first(self._content_issues(content))
        reviewed_at = utcnow()
        previous = self._repo.latest_review(fault.id, fault.revision)
        if previous is not None and reviewed_at <= previous.reviewed_at:
            reviewed_at = previous.reviewed_at + timedelta(microseconds=1)
        self._repo.add(
            KnowledgeReview(
                fault_id=fault.id,
                revision=fault.revision,
                reviewer_user_id=actor.id,
                decision=data.decision.value,
                notes=data.notes,
                content_hash=content_hash(content),
                reviewed_at=reviewed_at,
            )
        )
        fault.review_status = (ReviewStatus.APPROVED if approved else ReviewStatus.DRAFT).value
        self._audit(AuditAction.KNOWLEDGE_REVIEWED, actor, fault, {"decision": data.decision.value})
        return self._commit(fault)

    def _release(
        self, action: ReleaseAction, version: KnowledgeVersion, actor: User, notes: str | None
    ) -> KbRelease:
        sequence = self._repo.next_sequence()
        release = KbRelease(
            sequence=sequence,
            kb_version=f"kb-{sequence:06d}",
            action=action.value,
            knowledge_version_id=version.id,
            released_by_user_id=actor.id,
            notes=notes,
        )
        self._repo.add(release)
        return release

    def publish(self, actor: User, fault_id: uuid.UUID, notes: str | None = None) -> FaultResponse:
        ensure_role(actor, *EDITOR_ROLES)
        fault = self._lock(fault_id)
        self._require(fault, ReviewStatus.APPROVED)
        content = self._content(fault)
        digest = content_hash(content)
        review, approval = self._approval(fault)
        _raise_first(
            self._content_issues(content) + approval_issues(approval, _authors(fault), digest)
        )
        if review is None:  # pragma: no cover - covered by approval_issues
            raise invalid("approval_required", "Kayıt uzman onayından geçmemiştir.")
        version = KnowledgeVersion(
            id=uuid.uuid4(),
            fault_id=fault.id,
            revision=fault.revision,
            content_json=content,
            content_hash=digest,
            review_id=review.id,
            approved_by_user_id=review.reviewer_user_id,
            approved_at=review.reviewed_at,
            published_by_user_id=actor.id,
        )
        self._repo.add(version)
        self._db.flush()
        release = self._release(ReleaseAction.PUBLISH, version, actor, notes)
        fault.review_status = ReviewStatus.PUBLISHED.value
        fault.active_revision = fault.revision
        self._audit(
            AuditAction.KNOWLEDGE_PUBLISHED, actor, fault, {"kb_version": release.kb_version}
        )
        return self._commit(fault)

    def deprecate(self, actor: User, fault_id: uuid.UUID, reason: str) -> FaultResponse:
        ensure_role(actor, *EDITOR_ROLES)
        fault = self._lock(fault_id)
        if fault.active_revision is None:
            raise _conflict("invalid_transition", "Yalnızca yayındaki kayıtlar kaldırılabilir.")
        version = self._repo.version(fault.id, fault.active_revision)
        if version is None:
            raise not_found()
        release = self._release(ReleaseAction.DEPRECATE, version, actor, reason)
        fault.active_revision = None
        fault.review_status = ReviewStatus.DEPRECATED.value
        self._audit(
            AuditAction.KNOWLEDGE_DEPRECATED,
            actor,
            fault,
            {"kb_version": release.kb_version, "deprecated_revision": version.revision},
        )
        return self._commit(fault)

    def new_draft(self, actor: User, fault_id: uuid.UUID) -> FaultResponse:
        ensure_role(actor, *EDITOR_ROLES)
        fault = self._lock(fault_id)
        self._require(fault, ReviewStatus.APPROVED, ReviewStatus.PUBLISHED, ReviewStatus.DEPRECATED)
        previous = fault.review_status
        fault.revision += 1
        fault.review_status = ReviewStatus.DRAFT.value
        fault.submitted_at = None
        _add_contributor(fault, actor)
        self._audit(AuditAction.KNOWLEDGE_DRAFT_OPENED, actor, fault, {"previous": previous})
        return self._commit(fault)

    # History

    def reviews(self, actor: User, fault_id: uuid.UUID) -> list[KnowledgeReview]:
        ensure_role(actor, *EDITOR_ROLES)
        return self._repo.reviews(self._get(fault_id).id)

    def versions(self, actor: User, fault_id: uuid.UUID) -> list[VersionResponse]:
        ensure_role(actor, *EDITOR_ROLES)
        fault = self._get(fault_id)
        result = []
        for version in self._repo.versions(fault.id):
            release = self._repo.publish_release(version.id)
            result.append(
                VersionResponse(
                    id=version.id,
                    fault_id=version.fault_id,
                    revision=version.revision,
                    content=version.content_json,
                    content_hash=version.content_hash,
                    approved_by_user_id=version.approved_by_user_id,
                    approved_at=version.approved_at,
                    published_by_user_id=version.published_by_user_id,
                    published_at=version.published_at,
                    kb_version=release.kb_version if release else "",
                    is_active=fault.active_revision == version.revision,
                )
            )
        return result

    def releases(self, actor: User, limit: int, offset: int) -> tuple[list[KbRelease], int]:
        ensure_role(actor, *EDITOR_ROLES)
        return self._repo.releases(limit, offset)

    # Engine access

    def live_versions(self) -> list[KnowledgeVersion]:
        """Published snapshots available to the diagnosis engine."""
        versions = self._repo.live_versions()
        if self._allow_synthetic:
            return versions
        return [v for v in versions if not v.content_json.get("is_synthetic")]

    def current_kb_version(self) -> str | None:
        release = self._repo.latest_release()
        return release.kb_version if release else None

    def match(self, actor: User, data: MatchRequest) -> MatchResponse:
        ensure_role(actor, *EDITOR_ROLES)
        variant = None
        if data.variant_id is not None:
            variant = self._repo.variant(data.variant_id)
            if variant is None:
                raise invalid("unknown_variant", "Seçilen varyant katalogda bulunamadı.")
        if any(code not in self._labels for code in data.symptoms):
            raise invalid("unknown_symptom", "Belirti katalogda bulunamadı.")
        result = match(self.live_versions(), variant, data.symptoms, self._labels)
        return MatchResponse(
            status=result.status,
            message=result.message,
            kb_version=self.current_kb_version(),
            candidates=[
                MatchCandidateResponse(
                    fault_id=c.fault_id,
                    knowledge_version_id=c.knowledge_version_id,
                    revision=c.revision,
                    title=c.content["title"],
                    severity=FaultSeverity(c.content["severity"]),
                    evidence_level=EvidenceLevel(c.content["evidence_level"]),
                    is_synthetic=c.content["is_synthetic"],
                    matched_symptoms=list(c.matched_symptoms),
                    why_matched=[MatchReasonResponse(rule=r.rule, text=r.text) for r in c.reasons],
                    source_ids=[uuid.UUID(s["id"]) for s in c.content["sources"]],
                    published_at=c.published_at,
                )
                for c in result.candidates
            ],
        )
