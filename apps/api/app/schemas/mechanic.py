import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    model_validator,
)

from app.models.enums import (
    AppointmentStatus,
    AssignmentStatus,
    MechanicDocumentType,
    MessageKind,
    ServiceSpecialtyCode,
    ShareScope,
    VerificationStatus,
)
from app.schemas.auth import Email
from app.schemas.chronic import ChronicFault
from app.schemas.diagnostic import AttachmentResponse, SymptomResponse
from app.schemas.service import Note, Option, Specialties
from app.schemas.vehicle import Blank, StrictModel
from app.triage.rules import TriageLevel


def _printable(value: str) -> str:
    if any(ord(ch) < 32 and ch not in "\n\r\t" for ch in value) or "\x7f" in value:
        raise ValueError("control characters are not allowed")
    return value


MessageBody = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=2000),
    AfterValidator(_printable),
]
Summary = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=4000),
    AfterValidator(_printable),
]
PartName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
    AfterValidator(_printable),
]


# Mechanics


class MechanicProfileInput(StrictModel):
    credentials_summary: Annotated[Note, AfterValidator(_printable)]
    specialties: Specialties


class MechanicDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_type: MechanicDocumentType
    media_type: str
    size_bytes: int
    created_at: datetime


class BranchRef(BaseModel):
    id: uuid.UUID
    name: str


class MechanicMetrics(BaseModel):
    assigned: int
    responded: int
    completed: int
    average_response_minutes: int | None
    outcomes: int
    confirmed_outcomes: int
    disputed_outcomes: int


class MechanicProfile(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    verification_status: VerificationStatus
    credentials_summary: str | None
    specialties: list[Option]
    review_note: str | None
    reviewed_at: datetime | None
    branches: list[BranchRef]
    documents: list[MechanicDocumentResponse]
    metrics: MechanicMetrics
    created_at: datetime


class MechanicReview(StrictModel):
    action: Literal["verify", "suspend"]
    review_note: Annotated[Note | None, Blank] = None

    @model_validator(mode="after")
    def _note(self) -> Self:
        if self.action == "suspend" and not self.review_note:
            raise ValueError("review_note is required")
        return self


class BranchMechanicLink(StrictModel):
    email: Email


class BranchMechanicResponse(BaseModel):
    mechanic_id: uuid.UUID
    name: str
    verification_status: VerificationStatus
    specialties: list[ServiceSpecialtyCode]
    assignable: bool


# Assignments


class AssignmentCreate(StrictModel):
    mechanic_id: uuid.UUID


class ManagedAssignment(BaseModel):
    id: uuid.UUID
    appointment_id: uuid.UUID
    branch_id: uuid.UUID
    mechanic_id: uuid.UUID
    mechanic_name: str
    status: AssignmentStatus
    assigned_at: datetime
    responded_at: datetime | None


class AssignmentAction(StrictModel):
    action: Literal["accept", "decline", "start"]


# Shares


def _unique_scopes(values: list[ShareScope]) -> list[ShareScope]:
    return list(dict.fromkeys(values))


class ShareUpdate(StrictModel):
    scopes: Annotated[list[ShareScope], Field(max_length=4), AfterValidator(_unique_scopes)]
    policy_version: str


class ShareState(BaseModel):
    scope: ShareScope
    label: str
    description: str
    granted: bool
    granted_at: datetime | None


# Messages


class MessageCreate(StrictModel):
    body: MessageBody
    kind: MessageKind = MessageKind.MESSAGE


class MessageResponse(BaseModel):
    id: uuid.UUID
    assignment_id: uuid.UUID
    sender: Literal["owner", "mechanic"]
    mine: bool
    kind: MessageKind
    # HTML-escaped text.
    body: str
    created_at: datetime


# Outcomes


class Part(StrictModel):
    name: PartName
    quantity: Annotated[int, Field(ge=1, le=1000)] = 1


class RepairOutcomeCreate(StrictModel):
    confirmed_fault_id: uuid.UUID | None = None
    diagnosis_summary: Summary
    work_summary: Summary
    parts: Annotated[list[Part], Field(max_length=30)] = []
    resolved: StrictBool


class RepairOutcomeResponse(BaseModel):
    id: uuid.UUID
    assignment_id: uuid.UUID
    confirmed_fault_id: uuid.UUID | None
    confirmed_fault_title: str | None
    # HTML-escaped text fields.
    diagnosis_summary: str
    work_summary: str
    parts: list[dict[str, str | int]]
    resolved: bool
    customer_confirmed: bool
    customer_confirmed_at: datetime | None
    customer_disputed_at: datetime | None
    created_at: datetime


class OutcomeDecision(StrictModel):
    decision: Literal["confirm", "dispute"]


class FaultOption(BaseModel):
    fault_id: uuid.UUID
    title: str
    is_synthetic: bool


# Owner view


class OwnerAssignment(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    branch_name: str
    mechanic_name: str
    mechanic_verified: bool
    status: AssignmentStatus
    assigned_at: datetime
    responded_at: datetime | None
    active: bool
    can_message: bool
    shares: list[ShareState]
    policy_version: str
    outcome: RepairOutcomeResponse | None


# Mechanic view


class MechanicAppointment(BaseModel):
    requested_at: datetime
    confirmed_at: datetime | None
    status: AppointmentStatus


class MechanicCaseSummary(BaseModel):
    case_id: uuid.UUID
    assignment_id: uuid.UUID
    status: AssignmentStatus
    branch_name: str
    assigned_at: datetime
    shared_scopes: list[ShareScope]
    severity: TriageLevel | None
    vehicle_label: str | None
    # Only filled when both the symptoms and the vehicle are shared.
    chronic_fault: ChronicFault | None
    appointment: MechanicAppointment


class SharedSymptoms(BaseModel):
    severity: TriageLevel
    symptoms: list[SymptomResponse]
    warning_lights: list[str]
    description: str | None


class SharedVehicle(BaseModel):
    label: str
    make: str | None
    model: str | None
    model_year: int | None
    generation: str | None
    body_type: str | None
    engine_code: str | None
    engine_displacement: int | None
    fuel_type: str | None
    transmission: str | None
    mileage_km: int | None


class SharedContact(BaseModel):
    name: str
    phone: str | None


class MechanicCase(MechanicCaseSummary):
    can_message: bool
    symptoms: SharedSymptoms | None
    attachments: list[AttachmentResponse] | None
    vehicle: SharedVehicle | None
    contact: SharedContact | None
    outcome: RepairOutcomeResponse | None
