from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import Appointments, Paging, owned_resource, rate_limited, require_role
from app.models import Appointment, RoleName, User
from app.schemas.service import (
    AppointmentCreate,
    AppointmentDraft,
    AppointmentPreview,
    AppointmentResponse,
)
from app.schemas.vehicle import Page

router = APIRouter(prefix="/appointments", tags=["appointments"])

Owner = Annotated[User, Depends(require_role(RoleName.VEHICLE_OWNER))]
Writer = Annotated[
    User,
    Depends(
        rate_limited("appointment_write", "appointment_writes_max_per_user", RoleName.VEHICLE_OWNER)
    ),
]
Previewer = Annotated[
    User,
    Depends(
        rate_limited("service_search", "service_searches_max_per_user", RoleName.VEHICLE_OWNER)
    ),
]
OwnedAppointment = Annotated[
    Appointment, Depends(owned_resource(Appointment, "appointment_id", RoleName.VEHICLE_OWNER))
]


@router.post("/preview", response_model=AppointmentPreview)
def preview(
    user: Previewer, data: AppointmentDraft, appointments: Appointments
) -> AppointmentPreview:
    """Shows exactly what would be shared. Nothing is stored or sent."""
    return appointments.preview(user, data)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=AppointmentResponse)
def create(
    user: Writer, data: AppointmentCreate, appointments: Appointments
) -> AppointmentResponse:
    return appointments.create(user, data)


@router.get("", response_model=Page[AppointmentResponse])
def list_own(user: Owner, appointments: Appointments, page: Paging) -> Page[AppointmentResponse]:
    return page.wrap(*appointments.list_own(user, page.limit, page.offset))


@router.get("/{appointment_id}", response_model=AppointmentResponse)
def read(
    appointment: OwnedAppointment, user: Owner, appointments: Appointments
) -> AppointmentResponse:
    return appointments.read(user, appointment)


@router.post("/{appointment_id}/cancel", response_model=AppointmentResponse)
def cancel(
    appointment: OwnedAppointment, user: Writer, appointments: Appointments
) -> AppointmentResponse:
    return appointments.cancel(user, appointment)
