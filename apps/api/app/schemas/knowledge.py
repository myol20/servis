import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal, Self
from urllib.parse import urlsplit

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.models.enums import (
    EvidenceLevel,
    FaultSeverity,
    ReleaseAction,
    ReviewDecision,
    ReviewStatus,
    SourceType,
)
from app.schemas.diagnostic import Condition
from app.schemas.vehicle import (
    Blank,
    Displacement,
    FuelType,
    LongText,
    Mileage,
    ModelYear,
    StrictModel,
    Text50,
    Text100,
    Transmission,
    _past_date,
    _upper,
)
from app.triage.rules import Code


def _http_url(value: str) -> str:
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username:
        raise ValueError("invalid URL")
    return value


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
Step = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Steps = Annotated[list[Step], Field(max_length=20)]
SourceUrl = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=1000),
    AfterValidator(_http_url),
]
PastDate = Annotated[date, AfterValidator(_past_date)]
FaultCode = Annotated[str, BeforeValidator(_upper), StringConstraints(pattern=r"^[A-Z0-9-]{2,16}$")]
FaultCodes = Annotated[list[FaultCode], Field(max_length=20)]
LightCodes = Annotated[list[Code], Field(max_length=20)]


class ScopePayload(StrictModel):
    make_id: uuid.UUID
    model_id: uuid.UUID
    variant_id: uuid.UUID | None = None
    year_from: ModelYear | None = None
    year_to: ModelYear | None = None
    generation: Annotated[Text100 | None, Blank] = None
    body_type: Annotated[Text50 | None, Blank] = None
    engine_code: Annotated[Text50 | None, Blank] = None
    engine_displacement: Displacement | None = None
    fuel_type: FuelType | None = None
    transmission: Transmission | None = None
    market: Annotated[Text50 | None, Blank] = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.year_from and self.year_to and self.year_from > self.year_to:
            raise ValueError("invalid year range")
        return self


class SymptomLinkPayload(StrictModel):
    code: Code
    is_primary: bool = False
    when: Condition | None = None


class SourcePayload(StrictModel):
    source_name: Title
    source_type: SourceType
    source_url: Annotated[SourceUrl | None, Blank] = None
    document_reference: Annotated[Title | None, Blank] = None
    published_at: PastDate
    accessed_at: PastDate
    license_notes: LongText
    usage_scope: LongText
    market_match_verified: bool = False

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.source_url is None and self.document_reference is None:
            raise ValueError("source reference required")
        if self.accessed_at < self.published_at:
            raise ValueError("accessed before published")
        return self


Scopes = Annotated[list[ScopePayload], Field(max_length=50)]
Links = Annotated[list[SymptomLinkPayload], Field(max_length=30)]
Sources = Annotated[list[SourcePayload], Field(max_length=20)]


def _unique(values: list[str] | None) -> None:
    if values and len(set(values)) != len(values):
        raise ValueError("duplicate value")


class FaultCreate(StrictModel):
    title: Title
    description: Body
    severity: FaultSeverity
    verification_steps: Steps = []
    safe_user_actions: Steps = []
    professional_actions: Steps = []
    evidence_level: EvidenceLevel | None = None
    mileage_min_km: Mileage | None = None
    mileage_max_km: Mileage | None = None
    fault_codes: FaultCodes = []
    warning_lights: LightCodes = []
    is_synthetic: bool = False
    scopes: Scopes = []
    symptoms: Links = []
    sources: Sources = []

    @model_validator(mode="after")
    def _check(self) -> Self:
        _unique([s.code for s in self.symptoms])
        _unique(self.fault_codes)
        _unique(self.warning_lights)
        return self


class FaultUpdate(StrictModel):
    title: Title | None = None
    description: Body | None = None
    severity: FaultSeverity | None = None
    verification_steps: Steps | None = None
    safe_user_actions: Steps | None = None
    professional_actions: Steps | None = None
    evidence_level: EvidenceLevel | None = None
    mileage_min_km: Mileage | None = None
    mileage_max_km: Mileage | None = None
    fault_codes: FaultCodes | None = None
    warning_lights: LightCodes | None = None
    scopes: Scopes | None = None
    symptoms: Links | None = None
    sources: Sources | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        nullable = {"evidence_level", "mileage_min_km", "mileage_max_km"}
        for name in self.model_fields_set - nullable:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        _unique([s.code for s in self.symptoms or []])
        _unique(self.fault_codes)
        _unique(self.warning_lights)
        return self


class ReviewRequest(StrictModel):
    decision: ReviewDecision
    notes: Annotated[LongText | None, Blank] = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.decision == ReviewDecision.CHANGES_REQUESTED and self.notes is None:
            raise ValueError("notes required")
        return self


class PublishRequest(StrictModel):
    notes: Annotated[LongText | None, Blank] = None


class DeprecateRequest(StrictModel):
    reason: LongText


class ScopeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    make_id: uuid.UUID
    model_id: uuid.UUID
    variant_id: uuid.UUID | None
    year_from: int | None
    year_to: int | None
    generation: str | None
    body_type: str | None
    engine_code: str | None
    engine_displacement: int | None
    fuel_type: str | None
    transmission: str | None
    market: str | None


class SymptomLinkResponse(BaseModel):
    code: str
    label: str
    is_primary: bool
    when: Condition | None


class SourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source_name: str
    source_type: SourceType
    source_url: str | None
    document_reference: str | None
    published_at: date
    accessed_at: date
    license_notes: str
    usage_scope: str
    market_match_verified: bool


class FaultSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    severity: FaultSeverity
    review_status: ReviewStatus
    evidence_level: EvidenceLevel | None
    is_synthetic: bool
    revision: int
    active_revision: int | None
    created_by_user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class FaultResponse(FaultSummary):
    description: str
    verification_steps: list[str]
    safe_user_actions: list[str]
    professional_actions: list[str]
    mileage_min_km: int | None
    mileage_max_km: int | None
    fault_codes: list[str]
    warning_lights: list[str]
    contributor_user_ids: list[uuid.UUID]
    submitted_at: datetime | None
    scopes: list[ScopeResponse]
    symptoms: list[SymptomLinkResponse]
    sources: list[SourceResponse]


class ReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    fault_id: uuid.UUID
    revision: int
    reviewer_user_id: uuid.UUID
    decision: ReviewDecision
    notes: str | None
    content_hash: str
    reviewed_at: datetime


class VersionResponse(BaseModel):
    id: uuid.UUID
    fault_id: uuid.UUID
    revision: int
    content: dict[str, Any]
    content_hash: str
    approved_by_user_id: uuid.UUID
    approved_at: datetime
    published_by_user_id: uuid.UUID
    published_at: datetime
    kb_version: str
    is_active: bool


class ReleaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sequence: int
    kb_version: str
    action: ReleaseAction
    knowledge_version_id: uuid.UUID
    released_by_user_id: uuid.UUID
    notes: str | None
    created_at: datetime


class GateIssueResponse(BaseModel):
    code: str
    message: str


class GateResponse(BaseModel):
    fault_id: uuid.UUID
    review_status: ReviewStatus
    publishable: bool
    issues: list[GateIssueResponse]


class MatchRequest(StrictModel):
    variant_id: uuid.UUID | None = None
    symptoms: Annotated[list[Code], Field(max_length=30)] = []


class MatchReasonResponse(BaseModel):
    rule: str
    text: str


class MatchCandidateResponse(BaseModel):
    fault_id: uuid.UUID
    knowledge_version_id: uuid.UUID
    revision: int
    title: str
    severity: FaultSeverity
    evidence_level: EvidenceLevel
    is_synthetic: bool
    matched_symptoms: list[str]
    why_matched: list[MatchReasonResponse]
    source_ids: list[uuid.UUID]
    published_at: datetime


MatchStatus = Literal["matched", "missing_input", "no_published_knowledge", "no_match"]


class MatchResponse(BaseModel):
    status: MatchStatus
    message: str
    kb_version: str | None
    candidates: list[MatchCandidateResponse]
