import hashlib
import json
import unicodedata
import uuid
from collections.abc import Mapping
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    event,
    false,
)
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapped, Mapper, mapped_column, relationship

from app.models.base import Base, CreatedAt, JsonType, UUIDPrimaryKey, enum_check
from app.models.enums import (
    MaintenanceType,
    VariantRequestReason,
    VariantRequestStatus,
    VariantStatus,
)

VARIANT_IDENTITY_FIELDS = (
    "model_year",
    "generation",
    "body_type",
    "engine_code",
    "engine_displacement",
    "fuel_type",
    "transmission",
    "market",
)


def catalog_key(value: str) -> str:
    """Comparison form of a catalog label."""
    return " ".join(unicodedata.normalize("NFKC", value).split()).casefold()


def variant_identity(values: Mapping[str, Any]) -> str:
    parts = [
        catalog_key(value) if isinstance(value, str) else value
        for value in (values.get(field) for field in VARIANT_IDENTITY_FIELDS)
    ]
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()


class VehicleMake(UUIDPrimaryKey, Base):
    __tablename__ = "vehicle_makes"

    name: Mapped[str] = mapped_column(String(100), unique=True)
    country: Mapped[str | None] = mapped_column(String(100))


class VehicleModel(UUIDPrimaryKey, Base):
    __tablename__ = "vehicle_models"
    __table_args__ = (UniqueConstraint("make_id", "name"),)

    make_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicle_makes.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(100))

    make: Mapped[VehicleMake] = relationship()


class VehicleVariant(UUIDPrimaryKey, Base):
    __tablename__ = "vehicle_variants"
    __table_args__ = (
        CheckConstraint("model_year BETWEEN 1886 AND 2100", name="model_year_range"),
        CheckConstraint(
            "engine_displacement IS NULL OR engine_displacement > 0",
            name="engine_displacement_positive",
        ),
        Index("uq_vehicle_variants_identity", "model_id", "identity_key", unique=True),
    )

    model_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vehicle_models.id", ondelete="RESTRICT"), index=True
    )
    model_year: Mapped[int]
    generation: Mapped[str | None] = mapped_column(String(100))
    body_type: Mapped[str | None] = mapped_column(String(50))
    engine_code: Mapped[str | None] = mapped_column(String(50))
    # Cubic centimetres.
    engine_displacement: Mapped[int | None]
    fuel_type: Mapped[str | None] = mapped_column(String(32))
    transmission: Mapped[str | None] = mapped_column(String(32))
    market: Mapped[str | None] = mapped_column(String(50))
    notes: Mapped[str | None] = mapped_column(Text)
    # Digest of the identifying fields; keeps identical variants from being stored twice.
    identity_key: Mapped[str] = mapped_column(String(64))

    model: Mapped[VehicleModel] = relationship()


@event.listens_for(VehicleVariant, "before_insert")
@event.listens_for(VehicleVariant, "before_update")
def _set_identity_key(_: Mapper[VehicleVariant], __: Connection, target: VehicleVariant) -> None:
    target.identity_key = variant_identity(
        {field: getattr(target, field) for field in VARIANT_IDENTITY_FIELDS}
    )


class Vehicle(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "vehicles"
    __table_args__ = (
        CheckConstraint("mileage_km IS NULL OR mileage_km >= 0", name="mileage_km_non_negative"),
        enum_check("variant_status", VariantStatus),
        CheckConstraint(
            "(variant_status = 'verified' AND variant_id IS NOT NULL) "
            "OR (variant_status <> 'verified' AND variant_id IS NULL)",
            name="variant_status_matches_variant",
        ),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    variant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("vehicle_variants.id", ondelete="RESTRICT"), index=True
    )
    variant_status: Mapped[str] = mapped_column(
        String(16), server_default=VariantStatus.PENDING.value
    )
    # AES-256-GCM ciphertext only.
    vin_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    plate_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    mileage_km: Mapped[int | None]
    nickname: Mapped[str | None] = mapped_column(String(100))

    variant: Mapped[VehicleVariant | None] = relationship()


@event.listens_for(Vehicle, "before_insert")
def _default_variant_status(_: Mapper[Vehicle], __: Connection, target: Vehicle) -> None:
    if target.variant_status is None:
        has_variant = target.variant_id is not None or target.variant is not None
        status = VariantStatus.VERIFIED if has_variant else VariantStatus.PENDING
        target.variant_status = status.value


class VehicleMileageEntry(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "vehicle_mileage_history"
    __table_args__ = (
        CheckConstraint("mileage_km >= 0", name="mileage_km_non_negative"),
        Index("ix_vehicle_mileage_history_vehicle_id_created_at", "vehicle_id", "created_at"),
    )

    vehicle_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"))
    mileage_km: Mapped[int]
    previous_mileage_km: Mapped[int | None]
    decrease_confirmed: Mapped[bool] = mapped_column(default=False, server_default=false())
    recorded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class MaintenanceRecord(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "maintenance_records"
    __table_args__ = (
        CheckConstraint("mileage_km IS NULL OR mileage_km >= 0", name="mileage_km_non_negative"),
        enum_check("maintenance_type", MaintenanceType),
        Index("ix_maintenance_records_vehicle_id_performed_on", "vehicle_id", "performed_on"),
    )

    vehicle_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"))
    performed_on: Mapped[date] = mapped_column(Date)
    mileage_km: Mapped[int | None]
    maintenance_type: Mapped[str] = mapped_column(String(32))
    notes: Mapped[str | None] = mapped_column(Text)
    # Knowledge base fault this work was done for; never inferred from the notes.
    fault_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("fault_knowledge.id", ondelete="RESTRICT"), index=True
    )


class VariantVerificationRequest(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "variant_verification_requests"
    __table_args__ = (
        enum_check("status", VariantRequestStatus),
        enum_check("reason", VariantRequestReason),
        Index("ix_variant_verification_requests_status_created_at", "status", "created_at"),
    )

    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), index=True
    )
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    reason: Mapped[str] = mapped_column(String(16))
    # Catalog fields the user could provide; never contains VIN or plate.
    selection_json: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)
    details: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(16),
        default=VariantRequestStatus.PENDING.value,
        server_default=VariantRequestStatus.PENDING.value,
    )
    variant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("vehicle_variants.id", ondelete="RESTRICT")
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None]
    review_note: Mapped[str | None] = mapped_column(Text)
