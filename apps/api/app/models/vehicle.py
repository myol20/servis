import uuid

from sqlalchemy import CheckConstraint, ForeignKey, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPrimaryKey


class VehicleMake(UUIDPrimaryKey, Base):
    __tablename__ = "vehicle_makes"

    name: Mapped[str] = mapped_column(String(100), unique=True)
    country: Mapped[str | None] = mapped_column(String(100))


class VehicleModel(UUIDPrimaryKey, Base):
    __tablename__ = "vehicle_models"
    __table_args__ = (UniqueConstraint("make_id", "name"),)

    make_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vehicle_makes.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(100))


class VehicleVariant(UUIDPrimaryKey, Base):
    __tablename__ = "vehicle_variants"
    __table_args__ = (
        CheckConstraint("model_year BETWEEN 1886 AND 2100", name="model_year_range"),
        CheckConstraint(
            "engine_displacement IS NULL OR engine_displacement > 0",
            name="engine_displacement_positive",
        ),
    )

    model_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("vehicle_models.id", ondelete="RESTRICT"), index=True
    )
    model_year: Mapped[int]
    generation: Mapped[str | None] = mapped_column(String(100))
    engine_code: Mapped[str | None] = mapped_column(String(50))
    # Cubic centimetres.
    engine_displacement: Mapped[int | None]
    fuel_type: Mapped[str | None] = mapped_column(String(32))
    transmission: Mapped[str | None] = mapped_column(String(32))
    market: Mapped[str | None] = mapped_column(String(50))
    notes: Mapped[str | None] = mapped_column(Text)


class Vehicle(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "vehicles"
    __table_args__ = (
        CheckConstraint("mileage_km IS NULL OR mileage_km >= 0", name="mileage_km_non_negative"),
    )

    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    variant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("vehicle_variants.id", ondelete="RESTRICT"), index=True
    )
    # Ciphertext only; encryption is introduced with the vehicle profile in phase 3.
    vin_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    plate_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    mileage_km: Mapped[int | None]
    nickname: Mapped[str | None] = mapped_column(String(100))
