import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.api.deps import Paging, ServiceSearch, rate_limited, require_role
from app.core.errors import AppError
from app.models import RoleName, User
from app.models.enums import ServiceSpecialtyCode
from app.schemas.service import (
    BranchDetail,
    LocationConsent,
    LocationConsentRequest,
    SearchResponse,
    ServiceCatalog,
    ServiceMapResponse,
)
from app.services.service_search import DEFAULT_RADIUS_KM, MAX_RADIUS_KM

router = APIRouter(prefix="/services", tags=["services"])

Owner = Annotated[User, Depends(require_role(RoleName.VEHICLE_OWNER))]
Searcher = Annotated[
    User,
    Depends(
        rate_limited("service_search", "service_searches_max_per_user", RoleName.VEHICLE_OWNER)
    ),
]


@router.get("/catalog", response_model=ServiceCatalog)
def catalog(user: Owner, search: ServiceSearch) -> ServiceCatalog:
    return search.catalog(user)


@router.get("/location-consent", response_model=LocationConsent)
def read_location_consent(user: Owner, search: ServiceSearch) -> LocationConsent:
    return search.location_consent(user)


@router.post("/location-consent", response_model=LocationConsent)
def grant_location_consent(
    user: Searcher, data: LocationConsentRequest, search: ServiceSearch
) -> LocationConsent:
    return search.grant_location(user, data.granted, data.policy_version)


@router.delete("/location-consent", status_code=status.HTTP_204_NO_CONTENT)
def withdraw_location_consent(user: Searcher, search: ServiceSearch) -> None:
    search.withdraw_location(user)


@router.get("/nearby", response_model=SearchResponse)
def nearby(
    user: Searcher,
    search: ServiceSearch,
    page: Paging,
    response: Response,
    lat: Annotated[str | None, Query()] = None,
    lon: Annotated[str | None, Query()] = None,
    radius_km: Annotated[float, Query(gt=0, le=MAX_RADIUS_KM)] = DEFAULT_RADIUS_KM,
    specialty: ServiceSpecialtyCode | None = None,
) -> SearchResponse:
    """Coordinates are used only for this query and are never stored or logged."""
    response.headers["Cache-Control"] = "private, no-store"
    return search.nearby(user, lat, lon, radius_km, specialty, page.limit, page.offset)


@router.get("/search", response_model=SearchResponse)
def by_region(
    user: Searcher,
    search: ServiceSearch,
    page: Paging,
    request: Request,
    city: Annotated[str, Query(min_length=1, max_length=100)],
    district: Annotated[str | None, Query(max_length=100)] = None,
    specialty: ServiceSpecialtyCode | None = None,
) -> SearchResponse:
    if {"lat", "lon"} & set(request.query_params):
        raise AppError(
            "coordinates_not_accepted", "İl/ilçe araması konum bilgisi kabul etmez.", 422
        )
    return search.by_region(user, city, district, specialty, page.limit, page.offset)


@router.get("/map", response_model=ServiceMapResponse)
def country_map(user: Searcher, search: ServiceSearch, request: Request) -> ServiceMapResponse:
    """Public branch positions only; a user location is refused instead of being ignored."""
    if {"lat", "lon"} & set(request.query_params):
        raise AppError("coordinates_not_accepted", "Harita konum bilgisi kabul etmez.", 422)
    return search.country_map(user)


@router.get("/{branch_id}", response_model=BranchDetail)
def detail(branch_id: uuid.UUID, user: Owner, search: ServiceSearch) -> BranchDetail:
    return search.detail(user, branch_id)
