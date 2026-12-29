"""Service applications, branch management, documents and phone verification."""

import logging
import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, forbidden, not_found
from app.core.rate_limit import Limit, RateLimiter
from app.models import (
    PhoneVerification,
    RoleName,
    ServiceApplication,
    ServiceBranch,
    ServiceCompany,
    ServiceDocument,
    ServiceSpecialty,
    User,
    VerificationStatus,
)
from app.models.base import utcnow
from app.models.enums import ApplicationStatus, DocumentType, ServiceSpecialtyCode
from app.repositories.service import ServiceRepository
from app.schemas.service import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationReview,
    BranchCreate,
    BranchUpdate,
    DocumentResponse,
    Hours,
    ManagedBranch,
    PhoneVerificationResponse,
)
from app.services.access import ensure_role, get_owned_or_404
from app.services.attachments import too_large
from app.services.audit import AuditAction, record_audit
from app.services.diagnostic import discard_objects
from app.services.geocoding import GeocodeQuery, Geocoder, safe_geocode
from app.services.service_search import coordinates_of
from app.services.sms import CodeHasher, SmsMessage, SmsSender, generate_code
from app.services.storage import AttachmentStorage, StorageError, scan_upload

logger = logging.getLogger(__name__)

DOCUMENT_FORMATS: dict[str, tuple[str, bytes]] = {
    "application/pdf": ("pdf", b"%PDF-"),
    "image/jpeg": ("jpg", b"\xff\xd8\xff"),
    "image/png": ("png", b"\x89PNG\r\n\x1a\n"),
}
_EXTENSION_ALIASES = {"jpeg": "jpg"}

TRANSITIONS: dict[str, tuple[frozenset[ApplicationStatus], ApplicationStatus]] = {
    "start_review": (frozenset({ApplicationStatus.SUBMITTED}), ApplicationStatus.IN_REVIEW),
    "approve": (
        frozenset({ApplicationStatus.IN_REVIEW, ApplicationStatus.SUSPENDED}),
        ApplicationStatus.APPROVED,
    ),
    "reject": (frozenset({ApplicationStatus.IN_REVIEW}), ApplicationStatus.REJECTED),
    "suspend": (frozenset({ApplicationStatus.APPROVED}), ApplicationStatus.SUSPENDED),
}


def validate_document(content: bytes, content_type: str, extension: str, limit: int) -> str:
    declared = content_type.split(";", 1)[0].strip().lower()
    fmt = DOCUMENT_FORMATS.get(declared)
    ext = extension.strip().lower().lstrip(".")
    ext = _EXTENSION_ALIASES.get(ext, ext)
    known = {name for name, _ in DOCUMENT_FORMATS.values()}
    if fmt is None or ext not in known:
        raise AppError(
            "unsupported_media_type", "Yalnızca PDF, JPEG ve PNG belgeleri yüklenebilir.", 415
        )
    if not content:
        raise AppError("empty_attachment", "Dosya boş.", 422)
    if len(content) > limit:
        raise too_large(limit)
    if fmt[0] != ext or not content.startswith(fmt[1]):
        raise AppError(
            "attachment_content_mismatch", "Dosya içeriği bildirilen türle uyuşmuyor.", 415
        )
    return declared


def _hours(hours: Hours | None) -> dict[str, Any] | None:
    if hours is None:
        return None
    return {day: value.model_dump() for day, value in hours.items()}


def _storage_unavailable() -> AppError:
    return AppError("storage_unavailable", "Dosya deposuna şu anda ulaşılamıyor.", 503)


class ServiceNetworkService:
    def __init__(
        self,
        db: Session,
        settings: Settings,
        geocoder: Geocoder,
        sms: SmsSender,
        hasher: CodeHasher,
        storage: AttachmentStorage,
        limiter: RateLimiter,
    ) -> None:
        self._db = db
        self._settings = settings
        self._geocoder = geocoder
        self._sms = sms
        self._hasher = hasher
        self._storage = storage
        self._limiter = limiter
        self._repo = ServiceRepository(db, allow_synthetic=settings.is_development)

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

    # Presentation

    def _branch_view(self, branch: ServiceBranch) -> ManagedBranch:
        return ManagedBranch(
            id=branch.id,
            company_id=branch.company_id,
            company_name=branch.company.legal_name,
            name=branch.name,
            address=branch.address,
            city=branch.city,
            district=branch.district,
            phone=branch.phone,
            phone_verified=self._repo.phone_verified(branch),
            hours=branch.hours_json,
            specialties=[ServiceSpecialtyCode(s.specialty_code) for s in branch.specialties],
            capacity_per_day=branch.capacity_per_day,
            service_area_km=branch.service_area_km,
            active=branch.active,
            verification_status=VerificationStatus(branch.verification_status),
            company_verification_status=VerificationStatus(branch.company.verification_status),
            is_sponsored=branch.is_sponsored,
            coordinates=coordinates_of(branch),
        )

    def _application_view(self, application: ServiceApplication) -> ApplicationResponse:
        return ApplicationResponse(
            id=application.id,
            company_id=application.company_id,
            branch_id=application.branch_id,
            status=ApplicationStatus(application.status),
            notes=application.notes,
            review_note=application.review_note,
            reviewed_at=application.reviewed_at,
            created_at=application.created_at,
            branch=self._branch_view(application.branch),
            documents=[
                DocumentResponse.model_validate(d) for d in self._repo.documents(application.id)
            ],
        )

    # Branches

    def _locate(self, branch: ServiceBranch) -> None:
        if not branch.address:
            branch.location_geography = None
            return
        query = GeocodeQuery(branch.address, branch.city, branch.district)
        branch.location_geography = safe_geocode(self._geocoder, query)

    @staticmethod
    def _set_specialties(branch: ServiceBranch, codes: list[ServiceSpecialtyCode]) -> None:
        wanted = {code.value for code in codes}
        kept = [s for s in branch.specialties if s.specialty_code in wanted]
        present = {s.specialty_code for s in kept}
        branch.specialties = kept + [
            ServiceSpecialty(specialty_code=code) for code in sorted(wanted - present)
        ]

    def _new_branch(self, company: ServiceCompany, data: BranchCreate) -> ServiceBranch:
        branch = ServiceBranch(
            id=uuid.uuid4(),
            company=company,
            company_id=company.id,
            name=data.name,
            address=data.address,
            city=data.city,
            district=data.district,
            phone=data.phone,
            hours_json=_hours(data.hours),
            capacity_per_day=data.capacity_per_day,
            service_area_km=data.service_area_km,
            active=False,
            verification_status=VerificationStatus.PENDING.value,
            is_sponsored=False,
        )
        self._set_specialties(branch, data.specialties)
        self._locate(branch)
        self._repo.add(branch)
        return branch

    def branches(self, user: User, limit: int, offset: int) -> tuple[list[ManagedBranch], int]:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        rows, total = self._repo.managed_branches(user.id, limit, offset)
        return [self._branch_view(row) for row in rows], total

    def branch(self, user: User, branch: ServiceBranch) -> ManagedBranch:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        return self._branch_view(get_owned_or_404(branch, user))

    def update_branch(self, user: User, branch: ServiceBranch, data: BranchUpdate) -> ManagedBranch:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        get_owned_or_404(branch, user)
        branch = get_owned_or_404(self._repo.lock_branch(branch.id), user)
        fields = data.model_fields_set
        before = (branch.address, branch.city, branch.district, branch.phone)

        for name in ("name", "address", "city", "district", "phone", "capacity_per_day"):
            if name in fields:
                setattr(branch, name, getattr(data, name))
        if "hours" in fields:
            branch.hours_json = _hours(data.hours)
        if "service_area_km" in fields:
            branch.service_area_km = data.service_area_km
        if data.specialties is not None:
            self._set_specialties(branch, data.specialties)

        after = (branch.address, branch.city, branch.district, branch.phone)
        if before[:3] != after[:3]:
            self._locate(branch)
        reverification = False
        if before != after and branch.verification_status == VerificationStatus.VERIFIED.value:
            # Verified location or phone changed, so the branch needs a new review.
            branch.verification_status = VerificationStatus.PENDING.value
            branch.active = False
            reverification = True

        if data.active is not None:
            if data.active and branch.verification_status != VerificationStatus.VERIFIED.value:
                raise AppError(
                    "branch_not_verified", "Yalnızca doğrulanmış şubeler etkinleştirilebilir.", 409
                )
            branch.active = data.active

        if fields:
            self._audit(
                user,
                AuditAction.SERVICE_BRANCH_UPDATED,
                "service_branch",
                branch.id,
                fields=sorted(fields),
                reverification_required=reverification,
            )
        self._db.commit()
        return self._branch_view(branch)

    def set_sponsorship(self, user: User, branch_id: uuid.UUID, value: bool) -> ManagedBranch:
        ensure_role(user, RoleName.PLATFORM_ADMIN)
        branch = self._repo.lock_branch(branch_id)
        if branch is None:
            raise not_found()
        branch.is_sponsored = value
        self._audit(
            user,
            AuditAction.SERVICE_SPONSORSHIP_CHANGED,
            "service_branch",
            branch.id,
            is_sponsored=value,
        )
        self._db.commit()
        return self._branch_view(branch)

    # Applications

    def submit(self, user: User, data: ApplicationCreate) -> ApplicationResponse:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        if data.branch_id is not None:
            branch = get_owned_or_404(self._repo.branch(data.branch_id), user)
            branch = get_owned_or_404(self._repo.lock_branch(branch.id), user)
            if branch.verification_status != VerificationStatus.PENDING.value:
                raise AppError("application_not_allowed", "Bu şube için başvuru açılamaz.", 409)
            if self._repo.open_application(branch.id) is not None:
                raise AppError("application_exists", "Bu şube için açık bir başvuru var.", 409)
        else:
            if data.branch is None:
                raise AppError("validation_error", "Şube bilgileri eksik.", 422)
            if data.company_id is not None:
                company = get_owned_or_404(self._repo.company(data.company_id), user)
                if company.verification_status == VerificationStatus.SUSPENDED.value:
                    raise forbidden("Askıya alınmış şirket için başvuru yapılamaz.")
            else:
                company = ServiceCompany(
                    id=uuid.uuid4(),
                    legal_name=data.legal_name or "",
                    manager_user_id=user.id,
                    verification_status=VerificationStatus.PENDING.value,
                )
                self._repo.add(company)
                self._db.flush()
            branch = self._new_branch(company, data.branch)
            self._db.flush()

        application = ServiceApplication(
            id=uuid.uuid4(),
            company_id=branch.company_id,
            branch_id=branch.id,
            branch=branch,
            applicant_user_id=user.id,
            status=ApplicationStatus.SUBMITTED.value,
            notes=data.notes,
        )
        self._repo.add(application)
        self._audit(
            user,
            AuditAction.SERVICE_APPLICATION_SUBMITTED,
            "service_application",
            application.id,
            branch_id=str(branch.id),
        )
        self._db.commit()
        return self._application_view(application)

    def applications(
        self, user: User, limit: int, offset: int
    ) -> tuple[list[ApplicationResponse], int]:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        rows, total = self._repo.applications(user.id, None, limit, offset)
        return [self._application_view(row) for row in rows], total

    def application(self, user: User, application: ServiceApplication) -> ApplicationResponse:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        return self._application_view(get_owned_or_404(application, user))

    def review_queue(
        self, user: User, status: ApplicationStatus | None, limit: int, offset: int
    ) -> tuple[list[ApplicationResponse], int]:
        ensure_role(user, RoleName.PLATFORM_ADMIN)
        rows, total = self._repo.applications(None, status.value if status else None, limit, offset)
        return [self._application_view(row) for row in rows], total

    def review(
        self, user: User, application_id: uuid.UUID, data: ApplicationReview
    ) -> ApplicationResponse:
        ensure_role(user, RoleName.PLATFORM_ADMIN)
        application = self._repo.application(application_id)
        if application is None:
            raise not_found()
        branch = self._repo.lock_branch(application.branch_id)
        if branch is None:
            raise not_found()
        self._db.refresh(application)
        if branch.company.manager_user_id == user.id:
            raise forbidden("Kendi başvurunuzu inceleyemezsiniz.", "self_approval")

        allowed, target = TRANSITIONS[data.action]
        current = ApplicationStatus(application.status)
        stale = self._repo.latest_application_id(branch.id) != application.id or (
            current is ApplicationStatus.APPROVED
            and branch.verification_status != VerificationStatus.VERIFIED.value
        )
        if current not in allowed or stale:
            raise AppError("invalid_transition", "Bu durum geçişi yapılamaz.", 409)

        if target is ApplicationStatus.APPROVED:
            if not self._repo.documents(application.id):
                raise AppError("document_required", "Onay için en az bir belge gerekir.", 422)
            if not self._repo.phone_verified(branch):
                raise AppError("phone_verification_required", "Şube telefonu doğrulanmalıdır.", 422)
            company = branch.company
            if company.verification_status == VerificationStatus.SUSPENDED.value:
                raise AppError("company_suspended", "Şirket askıya alınmış.", 409)
            company.verification_status = VerificationStatus.VERIFIED.value
            branch.verification_status = VerificationStatus.VERIFIED.value
            branch.active = True
        elif target is ApplicationStatus.SUSPENDED:
            branch.verification_status = VerificationStatus.SUSPENDED.value
            branch.active = False

        application.status = target.value
        application.review_note = data.review_note
        application.reviewed_by_user_id = user.id
        application.reviewed_at = utcnow()
        self._audit(
            user,
            AuditAction.SERVICE_APPLICATION_REVIEWED,
            "service_application",
            application.id,
            previous=current.value,
            current=target.value,
        )
        self._db.commit()
        return self._application_view(application)

    # Documents

    def upload_document(
        self,
        user: User,
        application: ServiceApplication,
        document_type: DocumentType,
        content: bytes,
        content_type: str,
        extension: str,
    ) -> ServiceDocument:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        get_owned_or_404(application, user)
        if application.status not in {
            ApplicationStatus.SUBMITTED.value,
            ApplicationStatus.IN_REVIEW.value,
        }:
            raise AppError("application_closed", "Bu başvuruya belge eklenemez.", 409)
        scan_upload(self._storage, content, self._settings.attachment_max_bytes)
        media_type = validate_document(
            content, content_type, extension, self._settings.attachment_max_bytes
        )
        limit = self._settings.service_document_max_per_application
        if len(self._repo.documents(application.id)) >= limit:
            raise AppError("document_limit_reached", "Belge sınırına ulaşıldı.", 409)
        try:
            key = self._storage.put(content)
        except StorageError:
            raise _storage_unavailable() from None
        document = ServiceDocument(
            id=uuid.uuid4(),
            application_id=application.id,
            document_type=document_type.value,
            storage_key=key,
            media_type=media_type,
            size_bytes=len(content),
            uploaded_by_user_id=user.id,
        )
        try:
            self._repo.add(document)
            self._audit(
                user,
                AuditAction.SERVICE_DOCUMENT_UPLOADED,
                "service_document",
                document.id,
                application_id=str(application.id),
                document_type=document_type.value,
            )
            self._db.commit()
        except Exception:
            self._db.rollback()
            discard_objects(self._storage, [key])
            raise
        return document

    def download_document(
        self, user: User, application_id: uuid.UUID, document_id: uuid.UUID
    ) -> tuple[bytes, str, str]:
        application = self._repo.application(application_id)
        if not user.has_role(RoleName.PLATFORM_ADMIN):
            ensure_role(user, RoleName.SERVICE_MANAGER)
            application = get_owned_or_404(application, user)
        if application is None:
            raise not_found()
        document = self._repo.document(application.id, document_id)
        if document is None:
            raise not_found()
        try:
            content = self._storage.get(document.storage_key)
        except StorageError:
            raise _storage_unavailable() from None
        self._audit(
            user,
            AuditAction.SERVICE_DOCUMENT_ACCESSED,
            "service_document",
            document.id,
            application_id=str(application.id),
        )
        self._db.commit()
        extension = DOCUMENT_FORMATS[document.media_type][0]
        return content, document.media_type, f"belge-{document.id.hex[:8]}.{extension}"

    # Phone verification

    @staticmethod
    def _verification_view(row: PhoneVerification) -> PhoneVerificationResponse:
        return PhoneVerificationResponse(
            id=row.id,
            branch_id=row.branch_id,
            expires_at=row.expires_at,
            verified=row.verified_at is not None,
        )

    def send_phone_code(self, user: User, branch: ServiceBranch) -> PhoneVerificationResponse:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        get_owned_or_404(branch, user)
        branch = get_owned_or_404(self._repo.lock_branch(branch.id), user)
        if branch.phone is None:
            raise AppError("phone_required", "Şube telefonu tanımlı değil.", 422)
        if self._repo.phone_verified(branch):
            raise AppError("phone_already_verified", "Bu telefon zaten doğrulanmış.", 409)
        settings = self._settings
        digits = "".join(ch for ch in branch.phone if ch.isdigit())
        self._limiter.consume(
            Limit("phone_code_user", str(user.id), settings.phone_verification_max_per_user),
            Limit("phone_code_phone", digits, settings.phone_verification_max_per_phone),
            Limit("phone_code_total", "all", settings.phone_verification_max_total),
        )
        now = utcnow()
        previous = self._repo.latest_verification(branch.id)
        if previous is not None:
            if previous.verified_at is None:
                previous.expires_at = min(previous.expires_at, now)
            if now <= previous.created_at:
                now = previous.created_at + timedelta(microseconds=1)
        code = generate_code()
        verification_id = uuid.uuid4()
        row = PhoneVerification(
            id=verification_id,
            branch_id=branch.id,
            requested_by_user_id=user.id,
            phone=branch.phone,
            code_hash=self._hasher.digest(verification_id, code),
            attempts=0,
            expires_at=now + timedelta(seconds=settings.phone_verification_ttl_seconds),
            created_at=now,
        )
        self._repo.add(row)
        self._audit(user, AuditAction.PHONE_VERIFICATION_SENT, "service_branch", branch.id)
        self._db.flush()
        try:
            self._sms.send(SmsMessage(branch.phone, f"Doğrulama kodunuz: {code}"))
        except Exception as exc:
            self._db.rollback()
            logger.error("sms_delivery_failed", extra={"error_type": type(exc).__name__})
            raise AppError(
                "sms_unavailable", "Doğrulama kodu şu anda gönderilemiyor.", 503
            ) from None
        self._db.commit()
        return self._verification_view(row)

    def confirm_phone(
        self, user: User, branch: ServiceBranch, code: str
    ) -> PhoneVerificationResponse:
        ensure_role(user, RoleName.SERVICE_MANAGER)
        get_owned_or_404(branch, user)
        branch = get_owned_or_404(self._repo.lock_branch(branch.id), user)
        row = self._repo.latest_verification(branch.id)
        now = utcnow()
        if (
            row is None
            or row.verified_at is not None
            or row.phone != branch.phone
            or row.expires_at <= now
            or row.attempts >= self._settings.phone_verification_max_attempts
        ):
            raise AppError(
                "verification_expired", "Geçerli bir doğrulama kodu yok. Yeni kod isteyin.", 409
            )
        row.attempts += 1
        if not self._hasher.matches(row.id, code, row.code_hash):
            self._db.commit()
            raise AppError("invalid_code", "Doğrulama kodu hatalı.", 422)
        row.verified_at = now
        self._audit(user, AuditAction.PHONE_VERIFIED, "service_branch", branch.id)
        self._db.commit()
        return self._verification_view(row)
