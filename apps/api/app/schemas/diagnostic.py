import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.enums import CaseStatus, ConsentStatus
from app.schemas.chronic import ChronicFault
from app.schemas.vehicle import Blank, Mileage, StrictModel
from app.triage.rules import Code, SymptomSeverity, TriageLevel

MAX_DESCRIPTION = 2000
MAX_SYMPTOMS = 30

Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_DESCRIPTION)
]
Condition = Literal[
    "always",
    "cold_start",
    "warm_engine",
    "idle",
    "acceleration",
    "braking",
    "turning",
    "high_speed",
]
Onset = Literal["today", "this_week", "this_month", "longer"]


class SymptomPayload(StrictModel):
    code: Code
    severity: SymptomSeverity = SymptomSeverity.MEDIUM
    when: Condition | None = None
    onset: Onset | None = None


def _unique_symptoms(symptoms: list[SymptomPayload]) -> None:
    if len({s.code for s in symptoms}) != len(symptoms):
        raise ValueError("duplicate symptom")


Symptoms = Annotated[list[SymptomPayload], Field(max_length=MAX_SYMPTOMS)]
WarningLights = Annotated[list[Code], Field(max_length=20)]
Answers = Annotated[dict[Code, Code], Field(max_length=20)]


class CaseCreate(StrictModel):
    vehicle_id: uuid.UUID
    description: Annotated[Description | None, Blank] = None
    mileage_km: Mileage | None = None
    symptoms: Symptoms = []
    warning_lights: WarningLights = []

    @model_validator(mode="after")
    def _check(self) -> Self:
        _unique_symptoms(self.symptoms)
        return self


class CaseUpdate(StrictModel):
    description: Annotated[Description | None, Blank] = None
    mileage_km: Mileage | None = None
    symptoms: Symptoms | None = None
    warning_lights: WarningLights | None = None
    status: CaseStatus | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        for name in ("symptoms", "warning_lights", "status"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        _unique_symptoms(self.symptoms or [])
        return self


class SymptomsAdd(StrictModel):
    symptoms: Annotated[list[SymptomPayload], Field(min_length=1, max_length=MAX_SYMPTOMS)]

    @model_validator(mode="after")
    def _check(self) -> Self:
        _unique_symptoms(self.symptoms)
        return self


class TriageRequest(StrictModel):
    answers: Answers = {}


class SymptomResponse(BaseModel):
    code: str
    label: str
    severity: SymptomSeverity
    when: Condition | None
    onset: Onset | None


class TriageReasonResponse(BaseModel):
    rule_id: str
    category: str
    level: TriageLevel
    text: str


class FollowUpOptionResponse(BaseModel):
    id: str
    label: str


class FollowUpQuestionResponse(BaseModel):
    id: str
    text: str
    options: list[FollowUpOptionResponse]


class TriageContent(BaseModel):
    reasons: list[TriageReasonResponse]
    title: str
    message: str
    drive_advice: str
    safe_stop: list[str]
    support: str
    emergency_call: str | None
    follow_up_questions: list[FollowUpQuestionResponse]
    safe_checks: list[str]
    diagnosis_allowed: bool


class TriageResponse(TriageContent):
    id: uuid.UUID
    case_id: uuid.UUID
    level: TriageLevel
    matched_rule_ids: list[str]
    rules_version: str
    created_at: datetime


class AttachmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_id: uuid.UUID
    media_type: str
    size_bytes: int
    consent_status: ConsentStatus
    consent_updated_at: datetime | None
    created_at: datetime


class AttachmentConsentUpdate(StrictModel):
    consent_status: Literal[ConsentStatus.GRANTED, ConsentStatus.REVOKED]


class DownloadUrlResponse(BaseModel):
    url: str
    expires_at: datetime


class CaseResponse(BaseModel):
    id: uuid.UUID
    vehicle_id: uuid.UUID
    description: str | None
    mileage_km: int | None
    status: CaseStatus
    severity: TriageLevel
    symptoms: list[SymptomResponse]
    warning_lights: list[str]
    triage_answers: dict[str, str]
    attachments: list[AttachmentResponse]
    triage: TriageResponse
    chronic_fault: ChronicFault | None
    created_at: datetime
    updated_at: datetime


class CaseSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vehicle_id: uuid.UUID
    description: str | None
    mileage_km: int | None
    status: CaseStatus
    severity: TriageLevel
    chronic_fault: ChronicFault | None = None
    created_at: datetime
    updated_at: datetime


class CatalogOption(BaseModel):
    code: str
    label: str


class SymptomCategory(BaseModel):
    code: str
    label: str
    critical: bool
    symptoms: list[CatalogOption]


class SymptomCatalog(BaseModel):
    rules_version: str
    categories: list[SymptomCategory]
    warning_lights: list[CatalogOption]
    attachment_max_bytes: int
    attachment_media_types: list[str]
    attachment_extensions: list[str]
