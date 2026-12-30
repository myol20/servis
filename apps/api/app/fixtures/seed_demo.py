"""Loads the demo catalog and, for one account, sample history in a development database.

Part of the sample history is linked to ``SENTETİK`` knowledge base records so that past
faults can be shown. These records are invented and say nothing about the real models.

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
from app.fixtures.seed_knowledge import publish_synthetic, synthetic_account
from app.fixtures.seed_services import seed_synthetic_services
from app.models import (
    Appointment,
    BranchMechanic,
    CaseAssignment,
    CaseShare,
    CaseStatus,
    Consent,
    DiagnosticCase,
    FaultKnowledge,
    MaintenanceRecord,
    MaintenanceType,
    Mechanic,
    RepairOutcome,
    RoleName,
    ServiceBranch,
    ServiceCompany,
    ServiceSpecialty,
    TriageRecord,
    User,
    UserStatus,
    Vehicle,
    VehicleMake,
    VehicleMileageEntry,
    VehicleModel,
    VehicleVariant,
    VerificationStatus,
)
from app.models.base import utcnow
from app.models.enums import (
    AppointmentStatus,
    AssignmentStatus,
    ServiceSpecialtyCode,
    ShareScope,
)
from app.models.geo import GeoPoint
from app.repositories.mechanic import share_purpose
from app.schemas.diagnostic import CaseCreate, CaseUpdate, SymptomPayload
from app.schemas.vehicle import MaintenanceCreate, VehicleCreate, VehicleUpdate
from app.services.appointments import SHARE_POLICY_VERSION as APPOINTMENT_SHARE_POLICY_VERSION
from app.services.appointments import SHARE_PURPOSE as APPOINTMENT_SHARE_PURPOSE
from app.services.attachments import build_url_signer
from app.services.case_handover import SHARE_POLICY_VERSION, escape
from app.services.catalog_import import CatalogImportService
from app.services.diagnostic import DiagnosticService
from app.services.storage import LocalAttachmentStorage
from app.services.vehicle import VehicleService
from app.services.vin_decoder import NullVinDecoder
from app.triage import default_engine

DEMO_CATALOG = Path(__file__).with_name("demo_catalog.json")
DEMO_HISTORY = Path(__file__).with_name("demo_history.json")
DEMO_CHRONIC = Path(__file__).with_name("demo_chronic.json")
DEMO_STATIONS = Path(__file__).with_name("demo_stations.json")
CHRONIC_BRANCH = "SENTETİK Şube A1"
MECHANIC_EMAIL = "sentetik-usta@example.invalid"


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


def demo_stations() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(DEMO_STATIONS.read_text(encoding="utf-8"))
    return data


def seed_demo_stations(db: Session, settings: Settings) -> int:
    """Spread synthetic branches over the country so the map has something to show."""
    _require_development(settings)
    data = demo_stations()
    company = db.scalars(
        select(ServiceCompany).where(
            ServiceCompany.legal_name == data["company"], ServiceCompany.is_synthetic
        )
    ).first()
    if company is None:
        company = ServiceCompany(
            id=uuid.uuid4(),
            legal_name=data["company"],
            verification_status=VerificationStatus.VERIFIED.value,
            is_synthetic=True,
        )
        db.add(company)
        db.flush()
    existing = set(
        db.scalars(select(ServiceBranch.name).where(ServiceBranch.company_id == company.id))
    )
    created = 0
    for number, row in enumerate(data["stations"], start=1):
        name = f"SENTETİK İstasyon {row['city']} {row['district']}"
        if name in existing:
            continue
        db.add(
            ServiceBranch(
                id=uuid.uuid4(),
                company=company,
                name=name,
                address=f"SENTETİK Demo Adres {number}",
                city=row["city"],
                district=row["district"],
                phone=f"0000 000 01{number:02d}",
                hours_json=data["hours"],
                active=True,
                verification_status=VerificationStatus.VERIFIED.value,
                capacity_per_day=4,
                service_area_km=25,
                is_sponsored=row["sponsored"],
                location_geography=GeoPoint(row["lat"], row["lon"]),
                specialties=[ServiceSpecialty(specialty_code=c) for c in row["specialties"]],
            )
        )
        created += 1
    db.commit()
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


class _ChronicSeeder:
    """Links sample records to synthetic faults, as a mechanic's confirmed result would."""

    def __init__(
        self, db: Session, settings: Settings, owner: User, mechanic_email: str | None
    ) -> None:
        self._db = db
        self._settings = settings
        self._owner = owner
        branch = db.scalars(
            select(ServiceBranch)
            .join(ServiceCompany, ServiceCompany.id == ServiceBranch.company_id)
            .where(
                ServiceCompany.is_synthetic,
                ServiceCompany.verification_status == VerificationStatus.VERIFIED.value,
                ServiceBranch.verification_status == VerificationStatus.VERIFIED.value,
                ServiceBranch.active,
                ServiceBranch.name == CHRONIC_BRANCH,
            )
            .order_by(ServiceBranch.name)
        ).first()
        if branch is None:
            raise RuntimeError("Synthetic service branch was not found")
        self._branch = branch
        self._synthetic = self._profile(self._locked_account())
        self._mechanic = (
            self._profile(self._existing_account(mechanic_email))
            if mechanic_email
            else self._synthetic
        )

    def _locked_account(self) -> User:
        user = synthetic_account(
            self._db, self._settings, MECHANIC_EMAIL, "SENTETİK Usta", RoleName.MECHANIC
        )
        user.status = UserStatus.SUSPENDED.value
        return user

    def _existing_account(self, email: str) -> User:
        user = self._db.scalar(select(User).where(User.email == email.strip().lower()))
        if user is None or user.status != UserStatus.ACTIVE.value or user.id == self._owner.id:
            raise RuntimeError("Mechanic account must be active and differ from the owner")
        if not user.has_role(RoleName.MECHANIC):
            raise RuntimeError("Mechanic account does not have the mechanic role")
        return user

    def _profile(self, user: User) -> Mechanic:
        mechanic = self._db.scalar(select(Mechanic).where(Mechanic.user_id == user.id))
        if mechanic is None:
            mechanic = Mechanic(
                id=uuid.uuid4(),
                user_id=user.id,
                credentials_summary="SENTETİK demo usta profili",
                specialties=[ServiceSpecialtyCode.GENERAL.value],
            )
            self._db.add(mechanic)
        mechanic.verification_status = VerificationStatus.VERIFIED.value
        self._db.flush()
        link = select(BranchMechanic).where(
            BranchMechanic.branch_id == self._branch.id, BranchMechanic.mechanic_id == mechanic.id
        )
        if self._db.scalar(link) is None:
            self._db.add(BranchMechanic(branch_id=self._branch.id, mechanic_id=mechanic.id))
            self._db.flush()
        return mechanic

    def link(self, row: dict[str, Any]) -> int:
        """Add the missing links of one sample vehicle; edited or deleted records are skipped."""
        vehicle = self._db.scalars(
            select(Vehicle).where(
                Vehicle.owner_user_id == self._owner.id, Vehicle.nickname == row["nickname"]
            )
        ).first()
        fault = self._db.scalars(
            select(FaultKnowledge).where(
                FaultKnowledge.title == row["fault"], FaultKnowledge.is_synthetic
            )
        ).one()
        if vehicle is None:
            return 0
        created = self._link_case(vehicle, fault, row["case"])
        if "maintenance" in row:
            created += self._link_maintenance(vehicle, fault, row["maintenance"])
        return created

    def _link_maintenance(
        self, vehicle: Vehicle, fault: FaultKnowledge, item: dict[str, Any]
    ) -> int:
        records = self._db.scalars(
            select(MaintenanceRecord).where(
                MaintenanceRecord.vehicle_id == vehicle.id,
                MaintenanceRecord.maintenance_type == item["type"],
                MaintenanceRecord.notes == item["notes"],
                MaintenanceRecord.fault_id.is_(None),
            )
        ).all()
        for record in records:
            record.fault_id = fault.id
        return len(records)

    def _consent(self, purpose: str, policy: str, when: datetime) -> uuid.UUID:
        consent = Consent(
            id=uuid.uuid4(),
            user_id=self._owner.id,
            purpose=purpose,
            policy_version=policy,
            granted_at=when,
        )
        self._db.add(consent)
        self._db.flush()
        return consent.id

    def _link_case(self, vehicle: Vehicle, fault: FaultKnowledge, item: dict[str, Any]) -> int:
        case = self._db.scalars(
            select(DiagnosticCase).where(
                DiagnosticCase.vehicle_id == vehicle.id,
                DiagnosticCase.description == item["description"],
            )
        ).first()
        if case is None:
            return 0
        outcome = self._db.scalars(
            select(RepairOutcome).where(RepairOutcome.case_id == case.id)
        ).first()
        if outcome is not None:
            # Hand the demo record over when a usable mechanic account is given later.
            if outcome.mechanic_id == self._synthetic.id:
                assignment = self._db.get_one(CaseAssignment, outcome.assignment_id)
                assignment.mechanic_id = outcome.mechanic_id = self._mechanic.id
            return 0

        when = case.created_at
        appointment = Appointment(
            id=uuid.uuid4(),
            case_id=case.id,
            branch_id=self._branch.id,
            user_id=self._owner.id,
            consent_id=self._consent(
                APPOINTMENT_SHARE_PURPOSE, APPOINTMENT_SHARE_POLICY_VERSION, when
            ),
            requested_at=when + timedelta(days=1),
            confirmed_at=when,
            status=AppointmentStatus.CONFIRMED.value,
            shared_data_json={"items": []},
            created_at=when,
        )
        self._db.add(appointment)
        self._db.flush()
        assignment = CaseAssignment(
            id=uuid.uuid4(),
            case_id=case.id,
            mechanic_id=self._mechanic.id,
            branch_id=self._branch.id,
            appointment_id=appointment.id,
            status=AssignmentStatus.COMPLETED.value,
            assigned_at=when,
            responded_at=when,
        )
        self._db.add(assignment)
        self._db.flush()
        for scope in (ShareScope.SYMPTOMS, ShareScope.VEHICLE):
            self._db.add(
                CaseShare(
                    id=uuid.uuid4(),
                    assignment_id=assignment.id,
                    case_id=case.id,
                    scope=scope.value,
                    consent_id=self._consent(
                        share_purpose(scope.value), SHARE_POLICY_VERSION, when
                    ),
                )
            )
        done = when + timedelta(days=2)
        self._db.add(
            RepairOutcome(
                id=uuid.uuid4(),
                case_id=case.id,
                assignment_id=assignment.id,
                mechanic_id=self._mechanic.id,
                confirmed_fault_id=fault.id,
                confirmed_fault_title=fault.title,
                diagnosis_summary=escape(item["diagnosis"]),
                work_summary=escape(item["work"]),
                parts_json=[],
                resolved=True,
                customer_confirmed=True,
                customer_confirmed_at=done,
                created_at=done,
            )
        )
        self._db.flush()
        return 1


def seed_demo_chronic(
    db: Session, settings: Settings, owner_email: str, mechanic_email: str | None = None
) -> int:
    """Link the sample history to synthetic faults; also completes vehicles seeded earlier."""
    _require_development(settings)
    owner = _owner(db, owner_email)
    data = json.loads(DEMO_CHRONIC.read_text(encoding="utf-8"))
    seed_synthetic_services(db, settings)
    publish_synthetic(db, settings, data["faults"])
    seeder = _ChronicSeeder(db, settings, owner, mechanic_email)
    created = sum(seeder.link(row) for row in data["links"])
    db.commit()
    return created


def _owner(db: Session, email: str) -> User:
    owner = db.scalar(select(User).where(User.email == email.strip().lower()))
    if owner is None or owner.status != UserStatus.ACTIVE.value:
        raise RuntimeError("Owner account was not found or is not active")
    return owner


def seed_demo_history(db: Session, settings: Settings, owner_email: str) -> int:
    """Add the sample vehicles the account does not have yet; the account must exist."""
    _require_development(settings)
    owner = _owner(db, owner_email)
    existing = set(db.scalars(select(Vehicle.nickname).where(Vehicle.owner_user_id == owner.id)))
    pending = [row for row in demo_history() if row["nickname"] not in existing]
    seeder = _HistorySeeder(db, settings, owner)
    for row in pending:
        seeder.add_vehicle(row)
    return len(pending)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner-email", help="existing account that receives the sample history")
    parser.add_argument(
        "--mechanic-email",
        help="existing mechanic account that receives the sample cases in its inbox",
    )
    args = parser.parse_args()
    if args.mechanic_email and not args.owner_email:
        parser.error("--mechanic-email requires --owner-email")
    settings = get_settings()
    engine = build_engine(settings)
    try:
        with Session(engine, expire_on_commit=False) as db:
            variants = seed_demo_catalog(db, settings)
            sys.stdout.write(f"Demo katalog: {variants} varyant eklendi.\n")
            stations = seed_demo_stations(db, settings)
            sys.stdout.write(f"Demo istasyon (SENTETİK): {stations} şube eklendi.\n")
            if args.owner_email:
                vehicles = seed_demo_history(db, settings, args.owner_email)
                sys.stdout.write(f"Örnek geçmiş: {vehicles} araç eklendi.\n")
                links = seed_demo_chronic(db, settings, args.owner_email, args.mechanic_email)
                sys.stdout.write(f"Kronik arıza (SENTETİK): {links} kayıt bağlandı.\n")
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
