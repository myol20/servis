import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import Paging, Vehicles, owned_resource, rate_limited, require_role
from app.models import RoleName, User, Vehicle
from app.schemas.vehicle import (
    MaintenanceCreate,
    MaintenanceResponse,
    MileageEntryResponse,
    Page,
    VehicleCreate,
    VehicleResponse,
    VehicleUpdate,
    VinDecodeRequest,
    VinDecodeResponse,
    VinDecoderStatus,
)

router = APIRouter(prefix="/vehicles", tags=["vehicles"])

Owner = Annotated[User, Depends(require_role(RoleName.VEHICLE_OWNER))]
Writer = Annotated[
    User,
    Depends(rate_limited("vehicle_write", "vehicle_writes_max_per_user", RoleName.VEHICLE_OWNER)),
]
VinUser = Annotated[
    User,
    Depends(rate_limited("vin_decode", "vin_decode_max_per_user", RoleName.VEHICLE_OWNER)),
]
OwnedVehicle = Annotated[
    Vehicle, Depends(owned_resource(Vehicle, "vehicle_id", RoleName.VEHICLE_OWNER))
]


@router.get("", response_model=Page[VehicleResponse])
def list_vehicles(user: Owner, vehicles: Vehicles, page: Paging) -> Page[VehicleResponse]:
    items, total = vehicles.list_vehicles(user, page.limit, page.offset)
    return page.wrap(items, total)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=VehicleResponse)
def create_vehicle(user: Writer, data: VehicleCreate, vehicles: Vehicles) -> VehicleResponse:
    return vehicles.create(user, data)


@router.get("/vin-decode", response_model=VinDecoderStatus)
def vin_decoder_status(user: Owner, vehicles: Vehicles) -> VinDecoderStatus:
    return VinDecoderStatus(enabled=vehicles.vin_decoder_enabled)


@router.post("/vin-decode", response_model=VinDecodeResponse)
def decode_vin(user: VinUser, data: VinDecodeRequest, vehicles: Vehicles) -> VinDecodeResponse:
    return vehicles.decode_vin(user, data.vin)


@router.get("/{vehicle_id}", response_model=VehicleResponse)
def read_vehicle(vehicle: OwnedVehicle, user: Owner, vehicles: Vehicles) -> VehicleResponse:
    return vehicles.read(user, vehicle)


@router.patch("/{vehicle_id}", response_model=VehicleResponse)
def update_vehicle(
    vehicle: OwnedVehicle, user: Writer, data: VehicleUpdate, vehicles: Vehicles
) -> VehicleResponse:
    return vehicles.update(user, vehicle, data)


@router.delete("/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vehicle(vehicle: OwnedVehicle, user: Writer, vehicles: Vehicles) -> None:
    vehicles.delete(user, vehicle)


@router.get("/{vehicle_id}/mileage-history", response_model=Page[MileageEntryResponse])
def mileage_history(
    vehicle: OwnedVehicle, user: Owner, vehicles: Vehicles, page: Paging
) -> Page[MileageEntryResponse]:
    rows, total = vehicles.mileage_history(user, vehicle, page.limit, page.offset)
    return page.wrap([MileageEntryResponse.model_validate(row) for row in rows], total)


@router.get("/{vehicle_id}/maintenance-records", response_model=Page[MaintenanceResponse])
def list_maintenance(
    vehicle: OwnedVehicle, user: Owner, vehicles: Vehicles, page: Paging
) -> Page[MaintenanceResponse]:
    rows, total = vehicles.maintenance(user, vehicle, page.limit, page.offset)
    return page.wrap([MaintenanceResponse.model_validate(row) for row in rows], total)


@router.post(
    "/{vehicle_id}/maintenance-records",
    status_code=status.HTTP_201_CREATED,
    response_model=MaintenanceResponse,
)
def add_maintenance(
    vehicle: OwnedVehicle, user: Writer, data: MaintenanceCreate, vehicles: Vehicles
) -> MaintenanceResponse:
    return MaintenanceResponse.model_validate(vehicles.add_maintenance(user, vehicle, data))


@router.delete(
    "/{vehicle_id}/maintenance-records/{record_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_maintenance(
    vehicle: OwnedVehicle, user: Writer, record_id: uuid.UUID, vehicles: Vehicles
) -> None:
    vehicles.delete_maintenance(user, vehicle, record_id)
