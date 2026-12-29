import uuid
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CatalogImport, Paging, VariantReview, rate_limited
from app.api.v1.admin import PlatformAdmin
from app.models import RoleName, User, VariantRequestStatus
from app.schemas.vehicle import (
    CatalogImportReport,
    CatalogImportRequest,
    Page,
    VariantRequestResponse,
    VariantReviewRequest,
)
from app.services.variant_review import present_request

router = APIRouter(prefix="/admin", tags=["admin"])

Importer = Annotated[
    User,
    Depends(rate_limited("catalog_import", "catalog_import_max_per_user", RoleName.PLATFORM_ADMIN)),
]


@router.post("/vehicle-catalog/import", response_model=CatalogImportReport)
def import_catalog(
    actor: Importer, data: CatalogImportRequest, importer: CatalogImport
) -> CatalogImportReport:
    return importer.run(actor, data.format, data.content, data.dry_run)


@router.get("/variant-requests", response_model=Page[VariantRequestResponse])
def list_variant_requests(
    actor: PlatformAdmin,
    review: VariantReview,
    page: Paging,
    status: VariantRequestStatus | None = None,
) -> Page[VariantRequestResponse]:
    rows, total = review.list_requests(actor, status, page.limit, page.offset)
    return page.wrap([present_request(row) for row in rows], total)


@router.patch("/variant-requests/{request_id}", response_model=VariantRequestResponse)
def review_variant_request(
    actor: PlatformAdmin,
    request_id: uuid.UUID,
    data: VariantReviewRequest,
    review: VariantReview,
) -> VariantRequestResponse:
    return present_request(review.review(actor, request_id, data))
