import re
import uuid
from datetime import date, datetime, timedelta
from typing import Annotated, Any, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    model_validator,
)

from app.models.base import utcnow
from app.models.enums import (
    MaintenanceType,
    VariantRequestReason,
    VariantRequestStatus,
    VariantStatus,
)
from app.schemas.chronic import ChronicFault

FuelType = Literal["petrol", "diesel", "lpg", "cng", "hybrid", "electric"]
Transmission = Literal["manual", "automatic", "cvt", "dct"]

MAX_IMPORT_CHARS = 2_000_000
MAX_MILEAGE = 5_000_000

_VIN = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
_PLATE = re.compile(r"^[A-Z0-9]{5,12}$")


def _collapse(value: str) -> str:
    return " ".join(value.split())


def _blank_to_none(value: Any) -> Any:
    if isinstance(value, str) and not value.strip():
        return None
    return value


def _lower(value: Any) -> Any:
    return value.strip().lower() if isinstance(value, str) else value


def _upper(value: Any) -> Any:
    return value.strip().upper() if isinstance(value, str) else value


def _vin(secret: SecretStr) -> SecretStr:
    value = re.sub(r"[\s-]", "", secret.get_secret_value()).upper()
    if not _VIN.fullmatch(value):
        raise ValueError("invalid VIN")
    return SecretStr(value)


def _plate(secret: SecretStr) -> SecretStr:
    value = re.sub(r"[\s-]", "", secret.get_secret_value()).upper()
    if not _PLATE.fullmatch(value):
        raise ValueError("invalid plate")
    return SecretStr(value)


def _past_date(value: date) -> date:
    # One day of slack covers clients ahead of UTC.
    if value > utcnow().date() + timedelta(days=1) or value.year < 1886:
        raise ValueError("invalid date")
    return value


Text32 = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=32),
    AfterValidator(_collapse),
]
Text50 = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=50),
    AfterValidator(_collapse),
]
Text100 = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    AfterValidator(_collapse),
]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
ModelYear = Annotated[int, Field(ge=1886, le=2100)]
Displacement = Annotated[int, Field(gt=0, le=20_000)]
Mileage = Annotated[int, Field(ge=0, le=MAX_MILEAGE)]
Vin = Annotated[SecretStr, Field(min_length=1, max_length=40), AfterValidator(_vin)]
Plate = Annotated[SecretStr, Field(min_length=1, max_length=20), AfterValidator(_plate)]
Blank = BeforeValidator(_blank_to_none)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int


class MakeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    country: str | None


class ModelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    make_id: uuid.UUID
    name: str


class VariantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    model_id: uuid.UUID
    model_year: int
    generation: str | None
    body_type: str | None
    engine_code: str | None
    engine_displacement: int | None
    fuel_type: str | None
    transmission: str | None
    market: str | None
    notes: str | None


class VehicleVariantSummary(VariantResponse):
    make_id: uuid.UUID
    make_name: str
    model_name: str


class CatalogEntry(StrictModel):
    """One catalog row, as accepted by imports and the review queue."""

    make: Text100
    country: Annotated[Text100 | None, Blank] = None
    model: Text100
    model_year: ModelYear
    generation: Annotated[Text100 | None, Blank] = None
    body_type: Text50
    engine_code: Annotated[Text50 | None, Blank] = None
    engine_displacement: Annotated[Displacement | None, Blank] = None
    fuel_type: Annotated[FuelType, BeforeValidator(_lower)]
    transmission: Annotated[Transmission, BeforeValidator(_lower)]
    market: Annotated[Text50, BeforeValidator(_upper)]
    notes: Annotated[LongText | None, Blank] = None

    @model_validator(mode="after")
    def _require_engine(self) -> Self:
        if self.engine_code is None and self.engine_displacement is None:
            raise ValueError("engine_code or engine_displacement is required")
        return self


class CatalogImportRequest(StrictModel):
    format: Literal["csv", "json"]
    content: Annotated[str, Field(min_length=1, max_length=MAX_IMPORT_CHARS)]
    dry_run: bool = True


class ImportRowError(BaseModel):
    row: int
    field: str | None
    code: str
    message: str


class CatalogImportReport(BaseModel):
    dry_run: bool
    total_rows: int
    valid_rows: int
    created_rows: int
    failed_rows: int
    errors: list[ImportRowError]


class VariantSelection(StrictModel):
    make_id: uuid.UUID | None = None
    model_id: uuid.UUID | None = None
    model_year: ModelYear | None = None
    generation: Text100 | None = None
    body_type: Text50 | None = None
    engine_code: Text50 | None = None
    engine_displacement: Displacement | None = None
    fuel_type: Text32 | None = None
    transmission: Text32 | None = None
    market: Text50 | None = None


class VehicleCreate(VariantSelection):
    variant_id: uuid.UUID | None = None
    verification_reason: VariantRequestReason | None = None
    verification_details: Annotated[LongText | None, Blank] = None
    nickname: Annotated[Text100 | None, Blank] = None
    mileage_km: Mileage | None = None
    vin: Annotated[Vin | None, Blank] = None
    plate: Annotated[Plate | None, Blank] = None

    @model_validator(mode="after")
    def _one_path(self) -> Self:
        if (self.variant_id is None) == (self.verification_reason is None):
            raise ValueError("provide either variant_id or verification_reason")
        if self.variant_id is not None and self.verification_details is not None:
            raise ValueError("verification_details requires verification_reason")
        return self


class VehicleUpdate(StrictModel):
    nickname: Annotated[Text100 | None, Blank] = None
    mileage_km: Mileage | None = None
    confirm_mileage_decrease: bool = False
    vin: Annotated[Vin | None, Blank] = None
    plate: Annotated[Plate | None, Blank] = None
    variant_id: uuid.UUID | None = None
    make_id: uuid.UUID | None = None
    model_id: uuid.UUID | None = None
    verification_reason: VariantRequestReason | None = None
    verification_details: Annotated[LongText | None, Blank] = None

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        fields = self.model_fields_set
        if "mileage_km" in fields and self.mileage_km is None:
            raise ValueError("mileage_km cannot be cleared")
        if "variant_id" in fields and self.variant_id is None:
            raise ValueError("variant_id cannot be cleared")
        if self.variant_id is not None and self.verification_reason is not None:
            raise ValueError("provide either variant_id or verification_reason")
        changes_variant = self.variant_id is not None or self.verification_reason is not None
        if not changes_variant and (self.make_id or self.model_id):
            raise ValueError("make_id and model_id require a variant change")
        if self.verification_details is not None and self.verification_reason is None:
            raise ValueError("verification_details requires verification_reason")
        return self


class VehicleVerification(BaseModel):
    id: uuid.UUID
    status: VariantRequestStatus
    reason: VariantRequestReason
    selection: dict[str, Any]
    details: str | None
    review_note: str | None


class VehicleResponse(BaseModel):
    id: uuid.UUID
    nickname: str | None
    mileage_km: int | None
    variant_id: uuid.UUID | None
    variant_status: VariantStatus
    variant: VehicleVariantSummary | None
    verification: VehicleVerification | None
    vin_masked: str | None
    plate_masked: str | None
    created_at: datetime


class MileageEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    mileage_km: int
    previous_mileage_km: int | None
    decrease_confirmed: bool
    created_at: datetime


class MaintenanceCreate(StrictModel):
    performed_on: Annotated[date, AfterValidator(_past_date)]
    mileage_km: Mileage | None = None
    maintenance_type: MaintenanceType
    notes: Annotated[LongText | None, Blank] = None


class MaintenanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vehicle_id: uuid.UUID
    performed_on: date
    mileage_km: int | None
    maintenance_type: MaintenanceType
    notes: str | None
    created_at: datetime
    chronic_fault: ChronicFault | None = None


class VinDecodeRequest(StrictModel):
    vin: Vin


class VinSuggestion(BaseModel):
    make: str | None = None
    model: str | None = None
    model_year: int | None = None
    generation: str | None = None
    body_type: str | None = None
    engine_code: str | None = None
    engine_displacement: int | None = None
    fuel_type: str | None = None
    transmission: str | None = None


class VinDecodeResponse(BaseModel):
    enabled: bool
    suggestion: VinSuggestion | None
    candidates: list[VehicleVariantSummary]


class VinDecoderStatus(BaseModel):
    enabled: bool


class VariantRequestResponse(BaseModel):
    id: uuid.UUID
    vehicle_id: uuid.UUID
    requested_by_user_id: uuid.UUID
    reason: VariantRequestReason
    selection: dict[str, Any]
    details: str | None
    status: VariantRequestStatus
    variant_id: uuid.UUID | None
    reviewed_by_user_id: uuid.UUID | None
    reviewed_at: datetime | None
    review_note: str | None
    created_at: datetime


class VariantReviewRequest(StrictModel):
    action: Literal["approve", "reject", "create_variant"]
    variant_id: uuid.UUID | None = None
    new_variant: CatalogEntry | None = None
    review_note: Annotated[LongText | None, Blank] = None

    @model_validator(mode="after")
    def _payload_matches_action(self) -> Self:
        if (self.action == "approve") != (self.variant_id is not None):
            raise ValueError("variant_id is required for approve only")
        if (self.action == "create_variant") != (self.new_variant is not None):
            raise ValueError("new_variant is required for create_variant only")
        if self.action == "reject" and self.review_note is None:
            raise ValueError("review_note is required for reject")
        return self
