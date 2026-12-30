"""Public service search: consent-gated nearby search and city/district search."""

import logging
import uuid
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError, forbidden, not_found
from app.models import Consent, RoleName, ServiceBranch, User
from app.models.base import utcnow
from app.models.enums import ServiceSpecialtyCode
from app.models.geo import GeoPoint
from app.repositories.service import ServiceRepository
from app.schemas.service import (
    WEEKDAYS,
    BranchDetail,
    BranchSummary,
    Coordinates,
    DayAvailability,
    LocationConsent,
    MapBranch,
    Option,
    Region,
    SearchResponse,
    ServiceCatalog,
    ServiceMapResponse,
    SponsoredBranch,
)
from app.services.access import ensure_role
from app.services.audit import AuditAction, record_audit
from app.services.geocoding import region_key

logger = logging.getLogger(__name__)

LOCATION_PURPOSE = "location_search"
LOCATION_POLICY_VERSION = "location-v1"
MAX_RADIUS_KM = 100
DEFAULT_RADIUS_KM = 10
MAX_SPONSORED = 3
MAX_MAP_BRANCHES = 500
AVAILABILITY_DAYS = 14

SPECIALTY_LABELS: dict[ServiceSpecialtyCode, str] = {
    ServiceSpecialtyCode.GENERAL: "Genel bakım",
    ServiceSpecialtyCode.ENGINE: "Motor",
    ServiceSpecialtyCode.TRANSMISSION: "Şanzıman",
    ServiceSpecialtyCode.BRAKES: "Fren",
    ServiceSpecialtyCode.SUSPENSION: "Süspansiyon ve direksiyon",
    ServiceSpecialtyCode.ELECTRICAL: "Elektrik",
    ServiceSpecialtyCode.CLIMATE: "Klima",
    ServiceSpecialtyCode.TIRES: "Lastik",
    ServiceSpecialtyCode.BODY: "Kaporta",
}


def service_timezone(settings: Settings) -> timezone:
    return timezone(timedelta(minutes=settings.service_utc_offset_minutes))


def hours_on(branch: ServiceBranch, day: date) -> dict[str, Any] | None:
    if not branch.hours_json:
        return None
    hours: dict[str, Any] | None = branch.hours_json.get(WEEKDAYS[day.weekday()])
    return hours


def is_open_at(branch: ServiceBranch, local: datetime) -> bool | None:
    if branch.hours_json is None:
        return None
    hours = hours_on(branch, local.date())
    if hours is None:
        return False
    return bool(hours["open"] <= local.strftime("%H:%M") < hours["close"])


def day_bounds(day: date, tz: timezone) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, tzinfo=tz)
    return start, start + timedelta(days=1)


def coordinates_of(branch: ServiceBranch) -> Coordinates | None:
    point = branch.location_geography
    return None if point is None else Coordinates(lat=point.lat, lon=point.lon)


def parse_origin(lat: str | None, lon: str | None) -> GeoPoint:
    try:
        if lat is None or lon is None or len(lat) > 32 or len(lon) > 32:
            raise ValueError
        return GeoPoint(float(lat), float(lon))
    except ValueError:
        raise AppError("invalid_coordinates", "Geçerli bir konum gönderilmelidir.", 422) from None


class ServiceSearchService:
    def __init__(self, db: Session, settings: Settings) -> None:
        self._db = db
        self._settings = settings
        self._repo = ServiceRepository(db, allow_synthetic=settings.is_development)
        self._tz = service_timezone(settings)

    # Location consent

    def _consent(self, user: User) -> Consent | None:
        consent = self._repo.active_consent(user.id, LOCATION_PURPOSE)
        if consent is None or consent.policy_version != LOCATION_POLICY_VERSION:
            return None
        return consent

    def location_consent(self, user: User) -> LocationConsent:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        return LocationConsent(
            granted=self._consent(user) is not None, policy_version=LOCATION_POLICY_VERSION
        )

    def grant_location(self, user: User, granted: bool, policy_version: str) -> LocationConsent:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        if granted is not True:
            raise forbidden("Konum izni açıkça verilmelidir.", "location_consent_required")
        if policy_version != LOCATION_POLICY_VERSION:
            raise AppError("consent_policy_outdated", "İzin metni güncellendi.", 409)
        if self._consent(user) is None:
            consent = Consent(
                id=uuid.uuid4(),
                user_id=user.id,
                purpose=LOCATION_PURPOSE,
                policy_version=LOCATION_POLICY_VERSION,
            )
            self._repo.add(consent)
            record_audit(
                self._db,
                AuditAction.LOCATION_CONSENT_GRANTED,
                actor_user_id=user.id,
                entity_type="consent",
                entity_id=consent.id,
                metadata={"policy_version": LOCATION_POLICY_VERSION},
            )
            self._db.commit()
        return self.location_consent(user)

    def withdraw_location(self, user: User) -> None:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        for consent in self._repo.active_consents(user.id, LOCATION_PURPOSE):
            consent.withdrawn_at = max(utcnow(), consent.granted_at)
            record_audit(
                self._db,
                AuditAction.LOCATION_CONSENT_WITHDRAWN,
                actor_user_id=user.id,
                entity_type="consent",
                entity_id=consent.id,
            )
        self._db.commit()

    # Catalog and presentation

    def catalog(self, user: User) -> ServiceCatalog:
        consent = self.location_consent(user)
        cities: dict[str, tuple[str, dict[str, str]]] = {}
        for city, district in self._repo.regions():
            _, districts = cities.setdefault(region_key(city), (city, {}))
            districts.setdefault(region_key(district), district)
        regions = [
            Region(city=city, districts=sorted(districts.values(), key=region_key))
            for city, districts in sorted(cities.values(), key=lambda c: region_key(c[0]))
        ]
        return ServiceCatalog(
            specialties=[
                Option(code=c.value, label=label) for c, label in SPECIALTY_LABELS.items()
            ],
            regions=regions,
            location_consent=consent,
            max_radius_km=MAX_RADIUS_KM,
            default_radius_km=DEFAULT_RADIUS_KM,
        )

    def _summary(
        self, branch: ServiceBranch, distance: float | None = None, *, with_point: bool = True
    ) -> BranchSummary:
        local = utcnow().astimezone(self._tz)
        return BranchSummary(
            id=branch.id,
            name=branch.name,
            company_name=branch.company.legal_name,
            address=branch.address,
            city=branch.city,
            district=branch.district,
            phone=branch.phone,
            hours=branch.hours_json,
            specialties=[
                Option(
                    code=s.specialty_code,
                    label=SPECIALTY_LABELS[ServiceSpecialtyCode(s.specialty_code)],
                )
                for s in branch.specialties
            ],
            service_area_km=branch.service_area_km,
            capacity_per_day=branch.capacity_per_day,
            is_open_now=is_open_at(branch, local),
            is_synthetic=branch.company.is_synthetic,
            coordinates=coordinates_of(branch) if with_point else None,
            distance_km=None if distance is None else round(distance / 1000, 2),
        )

    @staticmethod
    def _sponsored(summary: BranchSummary) -> SponsoredBranch:
        return SponsoredBranch(**summary.model_dump())

    # Search

    def nearby(
        self,
        user: User,
        lat: str | None,
        lon: str | None,
        radius_km: float,
        specialty: ServiceSpecialtyCode | None,
        limit: int,
        offset: int,
    ) -> SearchResponse:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        # Consent is checked before the coordinates are even parsed.
        if self._consent(user) is None:
            raise forbidden(
                "Yakın servis araması için konum izni gerekir. İl ve ilçe ile arayabilirsiniz.",
                "location_consent_required",
            )
        origin = parse_origin(lat, lon)
        code = specialty.value if specialty else None
        radius_m = radius_km * 1000
        rows, total = self._repo.nearby(origin, radius_m, code, limit, offset)
        sponsored: list[tuple[ServiceBranch, float]] = []
        if self._settings.sponsored_listings:
            sponsored, _ = self._repo.nearby(
                origin, radius_m, code, MAX_SPONSORED, 0, sponsored_only=True
            )
        logger.info("service_search", extra={"mode": "nearby", "results": total})
        return SearchResponse(
            mode="nearby",
            organic=[self._summary(branch, distance) for branch, distance in rows],
            sponsored=[self._sponsored(self._summary(b, d)) for b, d in sponsored],
            total=total,
            limit=limit,
            offset=offset,
        )

    def by_region(
        self,
        user: User,
        city: str,
        district: str | None,
        specialty: ServiceSpecialtyCode | None,
        limit: int,
        offset: int,
    ) -> SearchResponse:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        city_key = region_key(city)
        district_key = region_key(district) if district and district.strip() else None
        pairs = [
            (c, d)
            for c, d in self._repo.regions()
            if region_key(c) == city_key and (district_key is None or region_key(d) == district_key)
        ]
        code = specialty.value if specialty else None
        rows, total = self._repo.in_regions(pairs, code, limit, offset)
        sponsored: list[ServiceBranch] = []
        if self._settings.sponsored_listings:
            sponsored, _ = self._repo.in_regions(pairs, code, MAX_SPONSORED, 0, sponsored_only=True)
        logger.info("service_search", extra={"mode": "region", "results": total})
        return SearchResponse(
            mode="region",
            organic=[self._summary(branch, with_point=False) for branch in rows],
            sponsored=[self._sponsored(self._summary(b, with_point=False)) for b in sponsored],
            total=total,
            limit=limit,
            offset=offset,
        )

    def country_map(self, user: User) -> ServiceMapResponse:
        """All listed branches with their own public position; no user location is involved."""
        ensure_role(user, RoleName.VEHICLE_OWNER)
        rows, total = self._repo.listed_branches(MAX_MAP_BRANCHES)
        show_sponsored = self._settings.sponsored_listings
        logger.info("service_search", extra={"mode": "map", "results": total})
        return ServiceMapResponse(
            items=[
                MapBranch(
                    **self._summary(branch).model_dump(),
                    sponsored_label="Sponsorlu" if show_sponsored and branch.is_sponsored else None,
                )
                for branch in rows
            ],
            total=total,
        )

    def detail(self, user: User, branch_id: uuid.UUID) -> BranchDetail:
        ensure_role(user, RoleName.VEHICLE_OWNER)
        branch = self._repo.listed_branch(branch_id)
        if branch is None:
            raise not_found()
        summary = self._summary(branch, with_point=False)
        return BranchDetail(**summary.model_dump(), availability=self._availability(branch))

    def _availability(self, branch: ServiceBranch) -> list[DayAvailability]:
        capacity = branch.capacity_per_day or 0
        if capacity == 0:
            return []
        today = utcnow().astimezone(self._tz).date()
        days = min(AVAILABILITY_DAYS, self._settings.appointment_max_days_ahead)
        start, _ = day_bounds(today, self._tz)
        booked = Counter(
            moment.astimezone(self._tz).date()
            for moment in self._repo.booked_between(branch.id, start, start + timedelta(days=days))
        )
        result = []
        for index in range(days):
            day = today + timedelta(days=index)
            hours = hours_on(branch, day)
            if branch.hours_json is not None and hours is None:
                continue
            result.append(
                DayAvailability(
                    date=day,
                    open=hours["open"] if hours else None,
                    close=hours["close"] if hours else None,
                    remaining=max(0, capacity - booked[day]),
                )
            )
        return result
