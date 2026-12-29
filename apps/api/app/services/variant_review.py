import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, not_found
from app.core.redaction import redact_text
from app.models import (
    RoleName,
    User,
    VariantRequestReason,
    VariantRequestStatus,
    VariantStatus,
    VariantVerificationRequest,
    VehicleVariant,
)
from app.models.base import utcnow
from app.repositories.vehicle import CatalogRepository, VariantRequestRepository, VehicleRepository
from app.schemas.vehicle import VariantRequestResponse, VariantReviewRequest
from app.services.access import ensure_role
from app.services.audit import AuditAction, record_audit
from app.services.catalog import CatalogWriter, invalid


def present_request(request: VariantVerificationRequest) -> VariantRequestResponse:
    return VariantRequestResponse(
        id=request.id,
        vehicle_id=request.vehicle_id,
        requested_by_user_id=request.requested_by_user_id,
        reason=VariantRequestReason(request.reason),
        selection=request.selection_json,
        details=request.details,
        status=VariantRequestStatus(request.status),
        variant_id=request.variant_id,
        reviewed_by_user_id=request.reviewed_by_user_id,
        reviewed_at=request.reviewed_at,
        review_note=request.review_note,
        created_at=request.created_at,
    )


class VariantReviewService:
    def __init__(self, db: Session) -> None:
        self._db = db
        self._requests = VariantRequestRepository(db)
        self._vehicles = VehicleRepository(db)
        self._catalog = CatalogRepository(db)

    def list_requests(
        self, actor: User, status: VariantRequestStatus | None, limit: int, offset: int
    ) -> tuple[list[VariantVerificationRequest], int]:
        ensure_role(actor, RoleName.PLATFORM_ADMIN)
        return self._requests.list_requests(status, limit, offset)

    def _variant_for(self, data: VariantReviewRequest) -> VehicleVariant | None:
        if data.variant_id is not None:
            variant = self._catalog.variant(data.variant_id)
            if variant is None:
                raise invalid("unknown_variant", "Seçilen varyant katalogda bulunamadı.")
            return variant
        if data.new_variant is not None:
            writer = CatalogWriter(self._db)
            if writer.exists(data.new_variant):
                raise AppError(
                    "duplicate_variant",
                    "Bu varyant katalogda zaten var. Mevcut varyantla onaylayın.",
                    409,
                )
            variant = writer.add(data.new_variant)
            self._db.flush()
            return variant
        return None

    def review(
        self, actor: User, request_id: uuid.UUID, data: VariantReviewRequest
    ) -> VariantVerificationRequest:
        ensure_role(actor, RoleName.PLATFORM_ADMIN)
        found = self._requests.get(request_id)
        if found is None:
            raise not_found()
        # Lock the vehicle before the request, matching the owner's update order.
        vehicle = self._vehicles.lock(found.vehicle_id)
        request = self._requests.lock(request_id)
        if vehicle is None or request is None:
            raise not_found()
        if request.status != VariantRequestStatus.PENDING.value:
            raise AppError("request_already_reviewed", "Bu talep zaten sonuçlandırılmış.", 409)

        try:
            variant = self._variant_for(data)
            if variant is None:
                request.status = VariantRequestStatus.REJECTED.value
                vehicle.variant_status = VariantStatus.REJECTED.value
            else:
                request.status = VariantRequestStatus.APPROVED.value
                request.variant_id = variant.id
                vehicle.variant = variant
                vehicle.variant_id = variant.id
                vehicle.variant_status = VariantStatus.VERIFIED.value
            request.reviewed_by_user_id = actor.id
            request.reviewed_at = utcnow()
            request.review_note = redact_text(data.review_note) if data.review_note else None
            record_audit(
                self._db,
                AuditAction.VARIANT_REQUEST_REVIEWED,
                actor_user_id=actor.id,
                entity_type="variant_verification_request",
                entity_id=request.id,
                metadata={
                    "action": data.action,
                    "vehicle_id": str(vehicle.id),
                    "variant_id": str(variant.id) if variant else None,
                },
            )
            self._db.commit()
        except IntegrityError:
            self._db.rollback()
            raise AppError(
                "catalog_conflict", "Katalog bu sırada değişti. Lütfen yeniden deneyin.", 409
            ) from None
        return request
