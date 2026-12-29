import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import Feedback, Paging, owned_resource, rate_limited, require_role
from app.models import DiagnosticCase, RoleName, User
from app.schemas.feedback import (
    FeedbackInput,
    LabelCreate,
    LabelingCase,
    LabelResponse,
    LabelReview,
    MlConsent,
    MlConsentRequest,
    SuggestionView,
)
from app.schemas.vehicle import Page


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(tags=["feedback"], dependencies=[Depends(_no_store)])


def _writer(role: RoleName) -> object:
    return Depends(rate_limited("feedback_write", "feedback_writes_max_per_user", role))


Owner = Annotated[User, Depends(require_role(RoleName.VEHICLE_OWNER))]
OwnerWriter = Annotated[User, _writer(RoleName.VEHICLE_OWNER)]
Mechanic = Annotated[User, Depends(require_role(RoleName.MECHANIC))]
MechanicWriter = Annotated[User, _writer(RoleName.MECHANIC)]
Expert = Annotated[User, Depends(require_role(RoleName.TECHNICAL_EDITOR))]
ExpertWriter = Annotated[User, _writer(RoleName.TECHNICAL_EDITOR)]
OwnedCase = Annotated[
    DiagnosticCase, Depends(owned_resource(DiagnosticCase, "case_id", RoleName.VEHICLE_OWNER))
]

CONSENT = "/consents/ml-training-data"
OWNED = "/diagnostic-cases/{case_id}/suggestions"
CASE = "/mechanic/cases/{case_id}"


@router.get(CONSENT, response_model=MlConsent)
def read_consent(user: Owner, feedback: Feedback) -> MlConsent:
    return feedback.ml_consent(user)


@router.post(CONSENT, response_model=MlConsent)
def grant_consent(user: OwnerWriter, data: MlConsentRequest, feedback: Feedback) -> MlConsent:
    return feedback.grant_ml_consent(user, data.granted, data.policy_version)


@router.delete(CONSENT, status_code=status.HTTP_204_NO_CONTENT)
def withdraw_consent(user: Owner, feedback: Feedback) -> None:
    feedback.withdraw_ml_consent(user)


@router.get(OWNED, response_model=list[SuggestionView])
def owner_suggestions(case: OwnedCase, user: Owner, feedback: Feedback) -> list[SuggestionView]:
    return feedback.owner_suggestions(user, case)


@router.post(f"{OWNED}/{{suggestion_id}}/feedback", response_model=SuggestionView)
def owner_feedback(
    case: OwnedCase,
    user: OwnerWriter,
    suggestion_id: uuid.UUID,
    data: FeedbackInput,
    feedback: Feedback,
) -> SuggestionView:
    return feedback.owner_feedback(user, case, suggestion_id, data)


@router.get(f"{CASE}/suggestions", response_model=list[SuggestionView])
def mechanic_suggestions(
    case_id: uuid.UUID, user: Mechanic, feedback: Feedback
) -> list[SuggestionView]:
    return feedback.mechanic_suggestions(user, case_id)


@router.post(f"{CASE}/suggestions/{{suggestion_id}}/feedback", response_model=SuggestionView)
def mechanic_feedback(
    case_id: uuid.UUID,
    suggestion_id: uuid.UUID,
    user: MechanicWriter,
    data: FeedbackInput,
    feedback: Feedback,
) -> SuggestionView:
    return feedback.mechanic_feedback(user, case_id, suggestion_id, data)


@router.get(f"{CASE}/labels", response_model=list[LabelResponse])
def mechanic_labels(case_id: uuid.UUID, user: Mechanic, feedback: Feedback) -> list[LabelResponse]:
    return feedback.mechanic_labels(user, case_id)


@router.post(f"{CASE}/labels", status_code=status.HTTP_201_CREATED, response_model=LabelResponse)
def mechanic_label(
    case_id: uuid.UUID, user: MechanicWriter, data: LabelCreate, feedback: Feedback
) -> LabelResponse:
    return feedback.mechanic_label(user, case_id, data)


@router.get("/labeling/cases", response_model=Page[LabelingCase])
def labeling_queue(user: Expert, feedback: Feedback, page: Paging) -> Page[LabelingCase]:
    return page.wrap(*feedback.queue(user, page.limit, page.offset))


@router.post(
    "/labeling/cases/{case_id}/labels",
    status_code=status.HTTP_201_CREATED,
    response_model=LabelResponse,
)
def expert_label(
    case_id: uuid.UUID, user: ExpertWriter, data: LabelCreate, feedback: Feedback
) -> LabelResponse:
    return feedback.expert_label(user, case_id, data)


@router.post("/labeling/labels/{label_id}/review", response_model=LabelResponse)
def review_label(
    label_id: uuid.UUID, user: ExpertWriter, data: LabelReview, feedback: Feedback
) -> LabelResponse:
    return feedback.review(user, label_id, data)
