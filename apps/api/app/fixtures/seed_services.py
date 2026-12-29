"""Loads the synthetic service network in a development database."""

import sys
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import build_engine
from app.models import ServiceBranch, ServiceCompany, ServiceSpecialty
from app.services.geocoding import FixtureGeocoder, GeocodeQuery, synthetic_services


def seed_synthetic_services(db: Session, settings: Settings) -> int:
    if not settings.is_development:
        raise RuntimeError("Synthetic services can only be loaded in development or test")
    data = synthetic_services()
    geocoder = FixtureGeocoder()
    existing = set(db.scalars(select(ServiceCompany.legal_name).where(ServiceCompany.is_synthetic)))
    created = 0
    for row in data["companies"]:
        if row["legal_name"] in existing:
            continue
        company = ServiceCompany(
            id=uuid.uuid4(),
            legal_name=row["legal_name"],
            verification_status=row["verification_status"],
            is_synthetic=True,
        )
        db.add(company)
        for item in row["branches"]:
            query = GeocodeQuery(item["address"], item["city"], item["district"])
            db.add(
                ServiceBranch(
                    id=uuid.uuid4(),
                    company=company,
                    name=item["name"],
                    address=item["address"],
                    city=item["city"],
                    district=item["district"],
                    phone=item["phone"],
                    hours_json=data["hours"],
                    active=item["active"],
                    verification_status=item["verification_status"],
                    capacity_per_day=item["capacity_per_day"],
                    service_area_km=item["service_area_km"],
                    is_sponsored=item["is_sponsored"],
                    location_geography=geocoder.geocode(query),
                    specialties=[ServiceSpecialty(specialty_code=c) for c in item["specialties"]],
                )
            )
            created += 1
    db.commit()
    return created


def main() -> int:
    settings = get_settings()
    engine = build_engine(settings)
    try:
        with Session(engine, expire_on_commit=False) as db:
            created = seed_synthetic_services(db, settings)
    finally:
        engine.dispose()
    sys.stdout.write(f"Sentetik servis ağı: {created} şube eklendi.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
