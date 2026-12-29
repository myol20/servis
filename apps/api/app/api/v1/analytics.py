import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import Analytics, owned_resource, rate_limited, require_role
from app.models import DiagnosticCase, RoleName, User
from app.schemas.analytics import (
    AnalyticsConsent,
    AnalyticsConsentRequest,
    PilotDashboard,
    PilotReviewInput,
    SatisfactionInput,
)


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(tags=["analytics"], dependencies=[Depends(_no_store)])


def _writer(*roles: RoleName) -> object:
    return Depends(rate_limited("analytics_write", "analytics_writes_max_per_user", *roles))


Owner = Annotated[User, Depends(require_role(RoleName.VEHICLE_OWNER))]
OwnerWriter = Annotated[User, _writer(RoleName.VEHICLE_OWNER)]
PlatformAdmin = Annotated[User, Depends(require_role(RoleName.PLATFORM_ADMIN))]
Reviewer = Annotated[User, _writer(RoleName.PLATFORM_ADMIN, RoleName.TECHNICAL_EDITOR)]
OwnedCase = Annotated[
    DiagnosticCase, Depends(owned_resource(DiagnosticCase, "case_id", RoleName.VEHICLE_OWNER))
]

CONSENT = "/consents/analytics"


@router.get(CONSENT, response_model=AnalyticsConsent)
def read_consent(user: Owner, analytics: Analytics) -> AnalyticsConsent:
    return analytics.consent(user)


@router.post(CONSENT, response_model=AnalyticsConsent)
def grant_consent(
    user: OwnerWriter, data: AnalyticsConsentRequest, analytics: Analytics
) -> AnalyticsConsent:
    return analytics.grant(user, data.granted, data.policy_version)


@router.delete(CONSENT, status_code=status.HTTP_204_NO_CONTENT)
def withdraw_consent(user: Owner, analytics: Analytics) -> None:
    analytics.withdraw(user)


@router.post("/diagnostic-cases/{case_id}/satisfaction", status_code=status.HTTP_204_NO_CONTENT)
def submit_satisfaction(
    case: OwnedCase, user: OwnerWriter, data: SatisfactionInput, analytics: Analytics
) -> None:
    analytics.satisfaction(user, case, data.score)


@router.post("/admin/pilot/cases/{case_id}/reviews", status_code=status.HTTP_204_NO_CONTENT)
def submit_review(
    case_id: uuid.UUID, user: Reviewer, data: PilotReviewInput, analytics: Analytics
) -> None:
    analytics.review(user, case_id, data)


@router.get("/admin/pilot/kpis", response_model=PilotDashboard)
def read_kpis(
    user: PlatformAdmin,
    analytics: Analytics,
    start: datetime | None = None,
    end: datetime | None = None,
) -> PilotDashboard:
    return analytics.dashboard(user, start, end)
