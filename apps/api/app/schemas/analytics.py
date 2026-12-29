from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, StrictBool, StrictInt

from app.schemas.vehicle import StrictModel


class AnalyticsConsent(BaseModel):
    purpose: Literal["analytics"]
    granted: bool
    granted_at: datetime | None
    policy_version: str


class AnalyticsConsentRequest(StrictModel):
    granted: StrictBool
    policy_version: str


class SatisfactionInput(StrictModel):
    score: StrictInt = Field(ge=1, le=5)


class PilotReviewInput(StrictModel):
    kind: Literal["routing", "triage"]
    # True marks a misrouting or a missed safety triage.
    failed: StrictBool


KpiKey = Literal[
    "misrouting_rate",
    "triage_misses",
    "service_response_time",
    "appointment_conversion",
    "resolution_rate",
    "satisfaction",
    "top3_hit_rate",
]


class Kpi(BaseModel):
    key: KpiKey
    label: str
    unit: Literal["ratio", "count", "seconds", "score"]
    value: float | None
    numerator: int | None
    sample_size: int
    # ``None`` means the target is still undecided.
    target: float | None


class PilotDashboard(BaseModel):
    generated_at: datetime
    start: datetime | None
    end: datetime | None
    event_count: int
    participant_count: int
    kpis: list[Kpi]
