import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import Catalog, Paging, require_role
from app.models import RoleName, User
from app.schemas.vehicle import MakeResponse, ModelResponse, Page, VariantResponse

router = APIRouter(prefix="/vehicle-catalog", tags=["vehicle-catalog"])

CatalogReader = Annotated[User, Depends(require_role(*RoleName))]


@router.get("/makes", response_model=Page[MakeResponse])
def list_makes(user: CatalogReader, catalog: Catalog, page: Paging) -> Page[MakeResponse]:
    rows, total = catalog.makes(page.limit, page.offset)
    return page.wrap([MakeResponse.model_validate(row) for row in rows], total)


@router.get("/models", response_model=Page[ModelResponse])
def list_models(
    user: CatalogReader, make_id: uuid.UUID, catalog: Catalog, page: Paging
) -> Page[ModelResponse]:
    rows, total = catalog.models(make_id, page.limit, page.offset)
    return page.wrap([ModelResponse.model_validate(row) for row in rows], total)


@router.get("/variants", response_model=Page[VariantResponse])
def list_variants(
    user: CatalogReader,
    model_id: uuid.UUID,
    catalog: Catalog,
    page: Paging,
    year: Annotated[int | None, Query(ge=1886, le=2100)] = None,
) -> Page[VariantResponse]:
    rows, total = catalog.variants(model_id, year, page.limit, page.offset)
    return page.wrap([VariantResponse.model_validate(row) for row in rows], total)
