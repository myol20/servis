"""Mechanic profiles, verification documents and branch membership."""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, forbidden, not_found
from app.models import (
    BranchMechanic,
    Mechanic,
    MechanicDocument,
    RoleName,
    ServiceBranch,
    User,
    UserStatus,
    VerificationStatus,
)
from app.models.base import utcnow
from app.models.enums import AssignmentStatus, MechanicDocumentType, ServiceSpecialtyCode
from app.repositories.mechanic import OPEN_ASSIGNMENTS, MechanicRepository
from app.repositories.resources import ResourceRepository
from app.repositories.service import ServiceRepository
from app.schemas.mechanic import (
    BranchMechanicResponse,
    BranchRef,
    MechanicDocumentResponse,
    MechanicMetrics,
    MechanicProfile,
    MechanicProfileInput,
    MechanicReview,
)
from app.schemas.service import Option
from app.services.access import ensure_role, get_owned_or_404
from app.services.audit import AuditAction, record_audit
from app.services.case_access import CaseAccessPolicy
from app.services.diagnostic import discard_objects
from app.services.service_network import DOCUMENT_FORMATS, validate_document
from app.services.service_search import SPECIALTY_LABELS
from app.services.storage import AttachmentStorage, StorageError, scan_upload


def storage_unavailable() -> AppError:
    return AppError("storage_unavailable", "Dosya deposuna şu anda ulaşılamıyor.", 503)


def _specialties(mechanic: Mechanic) -> list[ServiceSpecialtyCode]:
    known = {code.value for code in ServiceSpecialtyCode}
    return [ServiceSpecialtyCode(code) for code in mechanic.specialties or [] if code in known]


class MechanicService:
    def __init__(self, db: Session, settings: Settings, storage: AttachmentStorage) -> None:
        self._db = db
        self._settings = settings
        self._storage = storage
        self._repo = MechanicRepository(db)
        self._resources = ResourceRepository(db)
        self._services = ServiceRepository(db, allow_synthetic=settings.is_development)
        self._policy = CaseAccessPolicy(db, allow_synthetic=settings.is_development)

    def _audit(
        self, user: User, action: AuditAction, entity: str, entity_id: uuid.UUID, **meta: Any
    ) -> None:
        record_audit(
            self._db,
            action,
            actor_user_id=user.id,
            entity_type=entity,
            entity_id=entity_id,
            metadata=meta,
        )

    def _own(self, user: User) -> Mechanic:
        ensure_role(user, RoleName.MECHANIC)
        return get_owned_or_404(self._repo.for_user(user.id), user)

    def _name(self, mechanic: Mechanic) -> str:
        owner = self._repo.user(mechanic.user_id)
        return owner.name if owner is not None else ""

    def _metrics(self, mechanic_id: uuid.UUID) -> MechanicMetrics:
        assignments = self._repo.mechanic_assignments(mechanic_id)
        delays = [
            (row.responded_at - row.assigned_at).total_seconds()
            for row in assignments
            if row.responded_at is not None
        ]
        outcomes = self._repo.mechanic_outcomes(mechanic_id)
        return MechanicMetrics(
            assigned=len(assignments),
            responded=len(delays),
            completed=sum(row.status == AssignmentStatus.COMPLETED.value for row in assignments),
            average_response_minutes=round(sum(delays) / len(delays) / 60) if delays else None,
            outcomes=len(outcomes),
            confirmed_outcomes=sum(row.customer_confirmed for row in outcomes),
            disputed_outcomes=sum(row.customer_disputed_at is not None for row in outcomes),
        )

    def _profile(self, mechanic: Mechanic) -> MechanicProfile:
        branches = [
            branch
            for branch_id in self._resources.mechanic_branch_ids(mechanic.id)
            if (branch := self._services.branch(branch_id)) is not None
        ]
        return MechanicProfile(
            id=mechanic.id,
            user_id=mechanic.user_id,
            name=self._name(mechanic),
            verification_status=VerificationStatus(mechanic.verification_status),
            credentials_summary=mechanic.credentials_summary,
            specialties=[
                Option(code=code.value, label=SPECIALTY_LABELS[code])
                for code in _specialties(mechanic)
            ],
            review_note=mechanic.review_note,
            reviewed_at=mechanic.reviewed_at,
            branches=[
                BranchRef(id=branch.id, name=branch.name)
                for branch in sorted(branches, key=lambda b: (b.name, b.id))
            ],
            documents=[
                MechanicDocumentResponse.model_validate(row)
                for row in self._repo.documents(mechanic.id)
            ],
            metrics=self._metrics(mechanic.id),
            created_at=mechanic.created_at,
        )

    # Own profile

    def profile(self, user: User) -> MechanicProfile:
        return self._profile(self._own(user))

    def save_profile(self, user: User, data: MechanicProfileInput) -> MechanicProfile:
        ensure_role(user, RoleName.MECHANIC)
        mechanic = self._repo.for_user(user.id)
        specialties = [code.value for code in data.specialties]
        if mechanic is None:
            mechanic = Mechanic(
                id=uuid.uuid4(),
                user_id=user.id,
                verification_status=VerificationStatus.PENDING.value,
            )
            self._repo.add(mechanic)
        else:
            mechanic = get_owned_or_404(self._repo.lock_mechanic(mechanic.id), user)
            if mechanic.verification_status == VerificationStatus.SUSPENDED.value:
                raise forbidden("Askıdaki usta profili değiştirilemez.", "mechanic_suspended")
            changed = mechanic.credentials_summary != data.credentials_summary or set(
                mechanic.specialties or []
            ) != set(specialties)
            if changed and mechanic.verification_status == VerificationStatus.VERIFIED.value:
                mechanic.verification_status = VerificationStatus.PENDING.value
        mechanic.credentials_summary = data.credentials_summary
        mechanic.specialties = specialties
        self._audit(
            user,
            AuditAction.MECHANIC_PROFILE_SAVED,
            "mechanic",
            mechanic.id,
            status=mechanic.verification_status,
        )
        self._db.commit()
        return self._profile(mechanic)

    def upload_document(
        self,
        user: User,
        document_type: MechanicDocumentType,
        content: bytes,
        content_type: str,
        extension: str,
    ) -> MechanicDocument:
        mechanic = get_owned_or_404(self._repo.lock_mechanic(self._own(user).id), user)
        if mechanic.verification_status != VerificationStatus.PENDING.value:
            raise AppError(
                "mechanic_not_pending", "Belge yalnızca doğrulama beklerken yüklenebilir.", 409
            )
        scan_upload(self._storage, content, self._settings.attachment_max_bytes)
        media_type = validate_document(
            content, content_type, extension, self._settings.attachment_max_bytes
        )
        if (
            len(self._repo.documents(mechanic.id))
            >= self._settings.service_document_max_per_application
        ):
            raise AppError("document_limit_reached", "Belge sınırına ulaşıldı.", 409)
        try:
            key = self._storage.put(content)
        except StorageError:
            raise storage_unavailable() from None
        document = MechanicDocument(
            id=uuid.uuid4(),
            mechanic_id=mechanic.id,
            document_type=document_type.value,
            storage_key=key,
            media_type=media_type,
            size_bytes=len(content),
        )
        try:
            self._repo.add(document)
            self._audit(
                user,
                AuditAction.MECHANIC_DOCUMENT_UPLOADED,
                "mechanic_document",
                document.id,
                mechanic_id=str(mechanic.id),
                document_type=document_type.value,
            )
            self._db.commit()
        except Exception:
            self._db.rollback()
            discard_objects(self._storage, [key])
            raise
        return document

    def download_document(
        self, user: User, mechanic_id: uuid.UUID, document_id: uuid.UUID
    ) -> tuple[bytes, str, str]:
        mechanic = self._repo.mechanic(mechanic_id)
        if not user.has_role(RoleName.PLATFORM_ADMIN):
            ensure_role(user, RoleName.MECHANIC)
            mechanic = get_owned_or_404(mechanic, user)
        if mechanic is None:
            raise not_found()
        document = self._repo.document(mechanic.id, document_id)
        if document is None:
            raise not_found()
        try:
            content = self._storage.get(document.storage_key)
        except StorageError:
            raise storage_unavailable() from None
        self._audit(
            user,
            AuditAction.MECHANIC_DOCUMENT_ACCESSED,
            "mechanic_document",
            document.id,
            mechanic_id=str(mechanic.id),
        )
        self._db.commit()
        extension = DOCUMENT_FORMATS[document.media_type][0]
        return content, document.media_type, f"belge-{document.id.hex[:8]}.{extension}"

    # Platform admin

    def review_queue(
        self, user: User, status: VerificationStatus | None, limit: int, offset: int
    ) -> tuple[list[MechanicProfile], int]:
        ensure_role(user, RoleName.PLATFORM_ADMIN)
        rows, total = self._repo.mechanics(status.value if status else None, limit, offset)
        return [self._profile(row) for row in rows], total

    def review(self, user: User, mechanic_id: uuid.UUID, data: MechanicReview) -> MechanicProfile:
        ensure_role(user, RoleName.PLATFORM_ADMIN)
        mechanic = self._repo.lock_mechanic(mechanic_id)
        if mechanic is None:
            raise not_found()
        if mechanic.user_id == user.id:
            raise forbidden("Kendi usta profilinizi inceleyemezsiniz.", "self_approval")
        previous = VerificationStatus(mechanic.verification_status)
        target = (
            VerificationStatus.VERIFIED if data.action == "verify" else VerificationStatus.SUSPENDED
        )
        if previous is target:
            raise AppError("invalid_transition", "Bu durum geçişi yapılamaz.", 409)
        if target is VerificationStatus.VERIFIED:
            if not self._repo.documents(mechanic.id):
                raise AppError("document_required", "Onay için en az bir belge gerekir.", 422)
            if not _specialties(mechanic):
                raise AppError("specialty_required", "Onay için uzmanlık alanı gerekir.", 422)
        mechanic.verification_status = target.value
        mechanic.review_note = data.review_note
        mechanic.reviewed_by_user_id = user.id
        mechanic.reviewed_at = utcnow()
        self._audit(
            user,
            AuditAction.MECHANIC_REVIEWED,
            "mechanic",
            mechanic.id,
            previous=previous.value,
            current=target.value,
        )
        self._db.commit()
        return self._profile(mechanic)

    # Branch membership

    def _member(self, mechanic: Mechanic, branch_id: uuid.UUID) -> BranchMechanicResponse:
        return BranchMechanicResponse(
            mechanic_id=mechanic.id,
            name=self._name(mechanic),
            verification_status=VerificationStatus(mechanic.verification_status),
            specialties=_specialties(mechanic),
            assignable=self._policy.eligible(mechanic, branch_id),
        )

    def branch_members(
        self, user: User, branch: ServiceBranch, limit: int, offset: int
    ) -> tuple[list[BranchMechanicResponse], int]:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        get_owned_or_404(branch, user)
        rows, total = self._repo.branch_mechanics(branch.id, limit, offset)
        return [self._member(row, branch.id) for row in rows], total

    def link(self, user: User, branch: ServiceBranch, email: str) -> BranchMechanicResponse:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        get_owned_or_404(branch, user)
        branch = get_owned_or_404(self._services.lock_branch(branch.id), user)
        target = self._repo.user_by_email(email)
        mechanic = self._repo.for_user(target.id) if target is not None else None
        if (
            target is None
            or mechanic is None
            or target.status != UserStatus.ACTIVE.value
            or not target.has_role(RoleName.MECHANIC)
        ):
            raise not_found()
        if self._repo.branch_link(branch.id, mechanic.id) is not None:
            raise AppError("mechanic_already_linked", "Bu usta şubeye zaten bağlı.", 409)
        self._repo.add(BranchMechanic(branch_id=branch.id, mechanic_id=mechanic.id))
        self._audit(
            user,
            AuditAction.MECHANIC_BRANCH_LINKED,
            "mechanic",
            mechanic.id,
            branch_id=str(branch.id),
        )
        self._db.commit()
        return self._member(mechanic, branch.id)

    def unlink(self, user: User, branch: ServiceBranch, mechanic_id: uuid.UUID) -> None:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        get_owned_or_404(branch, user)
        branch = get_owned_or_404(self._services.lock_branch(branch.id), user)
        link = self._repo.branch_link(branch.id, mechanic_id)
        if link is None:
            raise not_found()
        self._repo.delete(link)
        for assignment in self._repo.mechanic_assignments(mechanic_id, OPEN_ASSIGNMENTS):
            if assignment.branch_id == branch.id:
                assignment.status = AssignmentStatus.CANCELLED.value
        self._audit(
            user,
            AuditAction.MECHANIC_BRANCH_UNLINKED,
            "mechanic",
            mechanic_id,
            branch_id=str(branch.id),
        )
        self._db.commit()
