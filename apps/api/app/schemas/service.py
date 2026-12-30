import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal, Self

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    model_validator,
)

from app.models.enums import (
    ApplicationStatus,
    AppointmentStatus,
    DocumentType,
    ServiceSpecialtyCode,
    VerificationStatus,
)
from app.schemas.vehicle import Blank, StrictModel, Text100

Weekday = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
WEEKDAYS: tuple[Weekday, ...] = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

Clock = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9 ()-]{7,20}$")]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Capacity = Annotated[int, Field(ge=0, le=1000)]
ServiceArea = Annotated[int, Field(ge=1, le=500)]


def _unique(values: list[ServiceSpecialtyCode]) -> list[ServiceSpecialtyCode]:
    return list(dict.fromkeys(values))


Specialties = Annotated[
    list[ServiceSpecialtyCode], Field(min_length=1, max_length=9), AfterValidator(_unique)
]


class OpeningHours(StrictModel):
    open: Clock
    close: Clock

    @model_validator(mode="after")
    def _order(self) -> Self:
        if self.close <= self.open:
            raise ValueError("close must be after open")
        return self


Hours = dict[Weekday, OpeningHours]


class Option(BaseModel):
    code: str
    label: str


class Region(BaseModel):
    city: str
    districts: list[str]


class LocationConsent(BaseModel):
    granted: bool
    policy_version: str


class LocationConsentRequest(StrictModel):
    granted: StrictBool
    policy_version: str


class ServiceCatalog(BaseModel):
    specialties: list[Option]
    regions: list[Region]
    location_consent: LocationConsent
    max_radius_km: int
    default_radius_km: int


class Coordinates(BaseModel):
    lat: float
    lon: float


class BranchSummary(BaseModel):
    id: uuid.UUID
    name: str
    company_name: str
    address: str | None
    city: str
    district: str
    phone: str | None
    hours: dict[str, Any] | None
    specialties: list[Option]
    service_area_km: int | None
    capacity_per_day: int | None
    is_open_now: bool | None
    is_synthetic: bool
    coordinates: Coordinates | None
    distance_km: float | None = None


class SponsoredBranch(BranchSummary):
    label: Literal["Sponsorlu"] = "Sponsorlu"


class SearchResponse(BaseModel):
    mode: Literal["nearby", "region"]
    organic: list[BranchSummary]
    sponsored: list[SponsoredBranch]
    total: int
    limit: int
    offset: int


class MapBranch(BranchSummary):
    sponsored_label: Literal["Sponsorlu"] | None = None


class ServiceMapResponse(BaseModel):
    items: list[MapBranch]
    total: int


class DayAvailability(BaseModel):
    date: date
    open: str | None
    close: str | None
    remaining: int


class BranchDetail(BranchSummary):
    availability: list[DayAvailability]


# Management


class BranchCreate(StrictModel):
    name: Name
    address: Address
    city: Text100
    district: Text100
    phone: Phone
    hours: Hours | None = None
    capacity_per_day: Capacity
    service_area_km: ServiceArea | None = None
    specialties: Specialties


class BranchUpdate(StrictModel):
    name: Name | None = None
    address: Address | None = None
    city: Text100 | None = None
    district: Text100 | None = None
    phone: Phone | None = None
    hours: Hours | None = None
    capacity_per_day: Capacity | None = None
    service_area_km: ServiceArea | None = None
    specialties: Specialties | None = None
    active: StrictBool | None = None

    @model_validator(mode="after")
    def _no_nulls(self) -> Self:
        for field in self.model_fields_set - {"hours", "service_area_km"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class ManagedBranch(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    name: str
    address: str | None
    city: str
    district: str
    phone: str | None
    phone_verified: bool
    hours: dict[str, Any] | None
    specialties: list[ServiceSpecialtyCode]
    capacity_per_day: int | None
    service_area_km: int | None
    active: bool
    verification_status: VerificationStatus
    company_verification_status: VerificationStatus
    is_sponsored: bool
    coordinates: Coordinates | None


class ApplicationCreate(StrictModel):
    company_id: uuid.UUID | None = None
    legal_name: Name | None = None
    branch_id: uuid.UUID | None = None
    branch: BranchCreate | None = None
    notes: Annotated[Note | None, Blank] = None

    @model_validator(mode="after")
    def _shape(self) -> Self:
        if self.branch_id is not None:
            if self.branch is not None or self.company_id is not None or self.legal_name:
                raise ValueError("branch_id cannot be combined with new branch data")
            return self
        if self.branch is None or (self.company_id is None) == (self.legal_name is None):
            raise ValueError("provide branch and either company_id or legal_name")
        return self


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application_id: uuid.UUID
    document_type: DocumentType
    media_type: str
    size_bytes: int
    created_at: datetime


class ApplicationResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    branch_id: uuid.UUID
    status: ApplicationStatus
    notes: str | None
    review_note: str | None
    reviewed_at: datetime | None
    created_at: datetime
    branch: ManagedBranch
    documents: list[DocumentResponse]


class ApplicationReview(StrictModel):
    action: Literal["start_review", "approve", "reject", "suspend"]
    review_note: Annotated[Note | None, Blank] = None

    @model_validator(mode="after")
    def _note(self) -> Self:
        if self.action in {"reject", "suspend"} and not self.review_note:
            raise ValueError("review_note is required")
        return self


class PhoneVerificationResponse(BaseModel):
    id: uuid.UUID
    branch_id: uuid.UUID
    expires_at: datetime
    verified: bool


class PhoneCode(StrictModel):
    code: Annotated[str, StringConstraints(pattern=r"^\d{6}$")]


class SponsorshipUpdate(StrictModel):
    is_sponsored: StrictBool


# Appointments

ShareField = Literal["vehicle", "symptoms", "description", "phone"]


def _unique_fields(values: list[ShareField]) -> list[ShareField]:
    return list(dict.fromkeys(values))


ShareFields = Annotated[list[ShareField], Field(max_length=4), AfterValidator(_unique_fields)]


class AppointmentDraft(StrictModel):
    case_id: uuid.UUID
    branch_id: uuid.UUID
    requested_at: AwareDatetime
    share_fields: ShareFields = ["vehicle", "symptoms", "description"]


class SharedItem(BaseModel):
    field: str
    label: str
    value: str


class AppointmentPreview(BaseModel):
    branch_id: uuid.UUID
    branch_name: str
    company_name: str
    requested_at: datetime
    items: list[SharedItem]
    policy_version: str
    preview_hash: str


class AppointmentCreate(AppointmentDraft):
    consent_granted: StrictBool = False
    policy_version: str | None = None
    preview_hash: Annotated[str | None, Field(max_length=64)] = None


class AppointmentResponse(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    branch_id: uuid.UUID
    branch_name: str
    requested_at: datetime
    confirmed_at: datetime | None
    status: AppointmentStatus
    consent_active: bool
    shared_items: list[SharedItem]
    created_at: datetime


class BranchAppointment(BaseModel):
    id: uuid.UUID
    branch_id: uuid.UUID
    requested_at: datetime
    confirmed_at: datetime | None
    status: AppointmentStatus
    shared_items: list[SharedItem]
    created_at: datetime


class AppointmentDecision(StrictModel):
    decision: Literal["confirm", "reject"]
