import uuid
from collections.abc import Sequence

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    Base,
    MaintenanceRecord,
    VariantRequestStatus,
    VariantVerificationRequest,
    Vehicle,
    VehicleMake,
    VehicleMileageEntry,
    VehicleModel,
    VehicleVariant,
)


class _Repository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def add(self, entity: Base) -> None:
        self._db.add(entity)

    def delete(self, entity: Base) -> None:
        self._db.delete(entity)

    def _page[T](self, query: Select[T], limit: int, offset: int) -> tuple[list[T], int]:
        total = self._db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
        rows = self._db.scalars(query.limit(limit).offset(offset))
        return list(rows), total or 0


class CatalogRepository(_Repository):
    def makes(self, limit: int, offset: int) -> tuple[list[VehicleMake], int]:
        return self._page(select(VehicleMake).order_by(VehicleMake.name), limit, offset)

    def all_makes(self) -> list[VehicleMake]:
        return list(self._db.scalars(select(VehicleMake)))

    def make(self, make_id: uuid.UUID) -> VehicleMake | None:
        return self._db.get(VehicleMake, make_id)

    def models(self, make_id: uuid.UUID, limit: int, offset: int) -> tuple[list[VehicleModel], int]:
        query = (
            select(VehicleModel).where(VehicleModel.make_id == make_id).order_by(VehicleModel.name)
        )
        return self._page(query, limit, offset)

    def models_of(self, make_id: uuid.UUID) -> list[VehicleModel]:
        return list(self._db.scalars(select(VehicleModel).where(VehicleModel.make_id == make_id)))

    def model(self, model_id: uuid.UUID) -> VehicleModel | None:
        return self._db.get(VehicleModel, model_id)

    def variants(
        self, model_id: uuid.UUID, year: int | None, limit: int, offset: int
    ) -> tuple[list[VehicleVariant], int]:
        query = select(VehicleVariant).where(VehicleVariant.model_id == model_id)
        if year is not None:
            query = query.where(VehicleVariant.model_year == year)
        query = query.order_by(
            VehicleVariant.model_year.desc(),
            VehicleVariant.generation,
            VehicleVariant.body_type,
            VehicleVariant.engine_code,
            VehicleVariant.engine_displacement,
            VehicleVariant.fuel_type,
            VehicleVariant.transmission,
            VehicleVariant.market,
            VehicleVariant.id,
        )
        return self._page(query, limit, offset)

    def variant(self, variant_id: uuid.UUID) -> VehicleVariant | None:
        return self._db.get(VehicleVariant, variant_id)

    def identity_keys(self, model_id: uuid.UUID) -> set[str]:
        return set(
            self._db.scalars(
                select(VehicleVariant.identity_key).where(VehicleVariant.model_id == model_id)
            )
        )

    def variants_for_year(self, model_id: uuid.UUID, year: int) -> list[VehicleVariant]:
        return list(
            self._db.scalars(
                select(VehicleVariant).where(
                    VehicleVariant.model_id == model_id, VehicleVariant.model_year == year
                )
            )
        )


class VehicleRepository(_Repository):
    def for_owner(self, owner_id: uuid.UUID, limit: int, offset: int) -> tuple[list[Vehicle], int]:
        query = (
            select(Vehicle)
            .where(Vehicle.owner_user_id == owner_id)
            .options(
                joinedload(Vehicle.variant)
                .joinedload(VehicleVariant.model)
                .joinedload(VehicleModel.make)
            )
            .order_by(Vehicle.created_at.desc(), Vehicle.id)
        )
        return self._page(query, limit, offset)

    def lock(self, vehicle_id: uuid.UUID) -> Vehicle | None:
        return self._db.scalar(
            select(Vehicle)
            .where(Vehicle.id == vehicle_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    def mileage_history(
        self, vehicle_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[VehicleMileageEntry], int]:
        query = (
            select(VehicleMileageEntry)
            .where(VehicleMileageEntry.vehicle_id == vehicle_id)
            .order_by(VehicleMileageEntry.created_at.desc(), VehicleMileageEntry.id)
        )
        return self._page(query, limit, offset)

    def maintenance(
        self, vehicle_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[MaintenanceRecord], int]:
        query = (
            select(MaintenanceRecord)
            .where(MaintenanceRecord.vehicle_id == vehicle_id)
            .order_by(
                MaintenanceRecord.performed_on.desc(),
                MaintenanceRecord.created_at.desc(),
                MaintenanceRecord.id,
            )
        )
        return self._page(query, limit, offset)

    def maintenance_faults(self, vehicle_id: uuid.UUID) -> list[uuid.UUID]:
        rows = self._db.scalars(
            select(MaintenanceRecord.fault_id).where(
                MaintenanceRecord.vehicle_id == vehicle_id,
                MaintenanceRecord.fault_id.is_not(None),
            )
        )
        return [fault_id for fault_id in rows if fault_id is not None]

    def maintenance_record(self, record_id: uuid.UUID) -> MaintenanceRecord | None:
        return self._db.get(MaintenanceRecord, record_id)


class VariantRequestRepository(_Repository):
    def list_requests(
        self, status: VariantRequestStatus | None, limit: int, offset: int
    ) -> tuple[list[VariantVerificationRequest], int]:
        query = select(VariantVerificationRequest)
        if status is not None:
            query = query.where(VariantVerificationRequest.status == status.value)
        query = query.order_by(VariantVerificationRequest.created_at, VariantVerificationRequest.id)
        return self._page(query, limit, offset)

    def get(self, request_id: uuid.UUID) -> VariantVerificationRequest | None:
        return self._db.get(VariantVerificationRequest, request_id)

    def lock(self, request_id: uuid.UUID) -> VariantVerificationRequest | None:
        return self._db.scalar(
            select(VariantVerificationRequest)
            .where(VariantVerificationRequest.id == request_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    def pending_for(self, vehicle_id: uuid.UUID) -> list[VariantVerificationRequest]:
        return list(
            self._db.scalars(
                select(VariantVerificationRequest).where(
                    VariantVerificationRequest.vehicle_id == vehicle_id,
                    VariantVerificationRequest.status == VariantRequestStatus.PENDING.value,
                )
            )
        )

    def latest_for(
        self, vehicle_ids: Sequence[uuid.UUID]
    ) -> dict[uuid.UUID, VariantVerificationRequest]:
        if not vehicle_ids:
            return {}
        rows = self._db.scalars(
            select(VariantVerificationRequest)
            .where(VariantVerificationRequest.vehicle_id.in_(vehicle_ids))
            .order_by(VariantVerificationRequest.created_at)
        )
        return {row.vehicle_id: row for row in rows}
