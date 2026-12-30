"""Loads the demo catalog and, for one account, sample history in a development database.

The catalog lists real makes and models from general knowledge. It has not been verified
against a licensed source (OD-06), so it is limited to development and test.
"""

import argparse
import json
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.db import build_engine
from app.core.encryption import build_field_cipher
from app.models import (
    CaseStatus,
    DiagnosticCase,
    MaintenanceRecord,
    MaintenanceType,
    TriageRecord,
    User,
    UserStatus,
    Vehicle,
    VehicleMake,
    VehicleMileageEntry,
    VehicleModel,
    VehicleVariant,
)
from app.models.base import utcnow
from app.schemas.diagnostic import CaseCreate, CaseUpdate, SymptomPayload
from app.schemas.vehicle import MaintenanceCreate, VehicleCreate, VehicleUpdate
from app.services.attachments import build_url_signer
from app.services.catalog_import import CatalogImportService
from app.services.diagnostic import DiagnosticService
from app.services.storage import LocalAttachmentStorage
from app.services.vehicle import VehicleService
from app.services.vin_decoder import NullVinDecoder
from app.triage import default_engine

DEMO_CATALOG = Path(__file__).with_name("demo_catalog.json")
DEMO_HISTORY = Path(__file__).with_name("demo_history.json")


def _require_development(settings: Settings) -> None:
    if not settings.is_development:
        raise RuntimeError("Demo data can only be loaded in development or test")


def demo_catalog_rows() -> dict[str, list[dict[str, Any]]]:
    """Expand the year ranges into one import row per variant, grouped by make."""
    data = json.loads(DEMO_CATALOG.read_text(encoding="utf-8"))
    rows: dict[str, list[dict[str, Any]]] = {}
    for make in data["makes"]:
        rows[make["make"]] = [
            {
                "make": make["make"],
                "country": make["country"],
                "model": model["model"],
                "model_year": year,
                "generation": generation["generation"],
                "body_type": body,
                "engine_displacement": engine["cc"],
                "fuel_type": engine["fuel"],
                "transmission": gear,
                "market": data["market"],
                "notes": data["notes"],
            }
            for model in make["models"]
            for generation in model["generations"]
            for body in generation["bodies"]
            for engine in generation["engines"]
            for gear in engine["gears"]
            for year in range(
                engine.get("from", generation["from"]), engine.get("to", generation["to"]) + 1
            )
        ]
    return rows


def demo_history() -> list[dict[str, Any]]:
    vehicles: list[dict[str, Any]] = json.loads(DEMO_HISTORY.read_text(encoding="utf-8"))[
        "vehicles"
    ]
    return vehicles


def seed_demo_catalog(db: Session, settings: Settings) -> int:
    _require_development(settings)
    created = 0
    for make, rows in demo_catalog_rows().items():
        report = CatalogImportService(db).run(None, "json", json.dumps(rows), dry_run=False)
        broken = [error for error in report.errors if error.code != "duplicate_in_catalog"]
        if broken:
            raise RuntimeError(f"Demo catalog row {broken[0].row} of {make} is invalid")
        created += report.created_rows
    return created


def _variant(db: Session, row: dict[str, Any]) -> VehicleVariant:
    query = (
        select(VehicleVariant)
        .filter_by(**row["variant"])
        .join(VehicleModel, VehicleModel.id == VehicleVariant.model_id)
        .join(VehicleMake, VehicleMake.id == VehicleModel.make_id)
        .where(VehicleMake.name == row["make"], VehicleModel.name == row["model"])
    )
    return db.scalars(query).one()


class _HistorySeeder:
    """Creates records through the services, then moves them back in time."""

    def __init__(self, db: Session, settings: Settings, owner: User) -> None:
        self._db = db
        self._owner = owner
        self._now = utcnow()
        storage = LocalAttachmentStorage(Path(settings.attachment_storage_dir))
        self._vehicles = VehicleService(db, build_field_cipher(settings), NullVinDecoder())
        self._cases = DiagnosticService(
            db, settings, default_engine(), storage, build_url_signer(settings)
        )

    def _at(self, days_ago: int) -> datetime:
        return self._now - timedelta(days=days_ago)

    def _get(self, vehicle_id: uuid.UUID) -> Vehicle:
        return self._db.get_one(Vehicle, vehicle_id)

    def add_vehicle(self, row: dict[str, Any]) -> None:
        first, *later = row["mileage"]
        created = self._vehicles.create(
            self._owner,
            VehicleCreate(
                variant_id=_variant(self._db, row).id,
                nickname=row["nickname"],
                mileage_km=first["km"],
            ),
        )
        vehicle = self._get(created.id)
        for reading in later:
            self._vehicles.update(self._owner, vehicle, VehicleUpdate(mileage_km=reading["km"]))
        vehicle.created_at = self._at(first["days_ago"])
        entries = self._db.scalars(
            select(VehicleMileageEntry)
            .where(VehicleMileageEntry.vehicle_id == vehicle.id)
            .order_by(VehicleMileageEntry.mileage_km)
        )
        for entry, reading in zip(entries, row["mileage"], strict=True):
            entry.created_at = self._at(reading["days_ago"])

        for item in row["maintenance"]:
            self._add_maintenance(vehicle, item)
        for item in row["cases"]:
            self._add_case(vehicle, item)
        self._db.commit()

    def _add_maintenance(self, vehicle: Vehicle, item: dict[str, Any]) -> None:
        when = self._at(item["days_ago"])
        record: MaintenanceRecord = self._vehicles.add_maintenance(
            self._owner,
            vehicle,
            MaintenanceCreate(
                performed_on=when.date(),
                mileage_km=item["km"],
                maintenance_type=MaintenanceType(item["type"]),
                notes=item["notes"],
            ),
        )
        record.created_at = when

    def _add_case(self, vehicle: Vehicle, item: dict[str, Any]) -> None:
        when = self._at(item["days_ago"])
        # The triage engine decides the level; the fixture never sets it.
        created = self._cases.create(
            self._owner,
            CaseCreate(
                vehicle_id=vehicle.id,
                description=item["description"],
                mileage_km=item["km"],
                symptoms=[SymptomPayload(code=code) for code in item["symptoms"]],
            ),
        )
        case = self._db.get_one(DiagnosticCase, created.id)
        if item["closed"]:
            self._cases.update(self._owner, case, CaseUpdate(status=CaseStatus.CLOSED))
        case.created_at = when
        case.updated_at = when
        self._db.get_one(TriageRecord, created.triage.id).created_at = when


def seed_demo_history(db: Session, settings: Settings, owner_email: str) -> int:
    """Add the sample vehicles the account does not have yet; the account must exist."""
    _require_development(settings)
    owner = db.scalar(select(User).where(User.email == owner_email.strip().lower()))
    if owner is None or owner.status != UserStatus.ACTIVE.value:
        raise RuntimeError("Owner account was not found or is not active")
    existing = set(db.scalars(select(Vehicle.nickname).where(Vehicle.owner_user_id == owner.id)))
    pending = [row for row in demo_history() if row["nickname"] not in existing]
    seeder = _HistorySeeder(db, settings, owner)
    for row in pending:
        seeder.add_vehicle(row)
    return len(pending)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner-email", help="existing account that receives the sample history")
    args = parser.parse_args()
    settings = get_settings()
    engine = build_engine(settings)
    try:
        with Session(engine, expire_on_commit=False) as db:
            variants = seed_demo_catalog(db, settings)
            sys.stdout.write(f"Demo katalog: {variants} varyant eklendi.\n")
            if args.owner_email:
                vehicles = seed_demo_history(db, settings, args.owner_email)
                sys.stdout.write(f"Örnek geçmiş: {vehicles} araç eklendi.\n")
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
