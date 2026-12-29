import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import Knowledge, Paging, rate_limited, require_role
from app.knowledge.gate import EDITOR_ROLES, REVIEWER_ROLES
from app.models import User
from app.models.enums import ReviewStatus
from app.schemas.knowledge import (
    DeprecateRequest,
    FaultCreate,
    FaultResponse,
    FaultSummary,
    FaultUpdate,
    GateResponse,
    MatchRequest,
    MatchResponse,
    PublishRequest,
    ReleaseResponse,
    ReviewRequest,
    ReviewResponse,
    VersionResponse,
)
from app.schemas.vehicle import Page

router = APIRouter(prefix="/admin/knowledge-base", tags=["knowledge-base"])

Editor = Annotated[User, Depends(require_role(*EDITOR_ROLES))]
Writer = Annotated[
    User,
    Depends(rate_limited("knowledge_write", "knowledge_writes_max_per_user", *EDITOR_ROLES)),
]
Reviewer = Annotated[
    User,
    Depends(rate_limited("knowledge_write", "knowledge_writes_max_per_user", *REVIEWER_ROLES)),
]


@router.get("/faults", response_model=Page[FaultSummary])
def list_faults(
    actor: Editor, knowledge: Knowledge, page: Paging, review_status: ReviewStatus | None = None
) -> Page[FaultSummary]:
    rows, total = knowledge.list_faults(actor, review_status, page.limit, page.offset)
    return page.wrap([FaultSummary.model_validate(row) for row in rows], total)


@router.post("/faults", status_code=status.HTTP_201_CREATED, response_model=FaultResponse)
def create_fault(actor: Writer, data: FaultCreate, knowledge: Knowledge) -> FaultResponse:
    return knowledge.create(actor, data)


@router.get("/faults/{fault_id}", response_model=FaultResponse)
def get_fault(actor: Editor, fault_id: uuid.UUID, knowledge: Knowledge) -> FaultResponse:
    return knowledge.get(actor, fault_id)


@router.patch("/faults/{fault_id}", response_model=FaultResponse)
def update_fault(
    actor: Writer, fault_id: uuid.UUID, data: FaultUpdate, knowledge: Knowledge
) -> FaultResponse:
    return knowledge.update(actor, fault_id, data)


@router.delete("/faults/{fault_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_fault(actor: Writer, fault_id: uuid.UUID, knowledge: Knowledge) -> None:
    knowledge.delete(actor, fault_id)


@router.get("/faults/{fault_id}/publish-gate", response_model=GateResponse)
def publish_gate(actor: Editor, fault_id: uuid.UUID, knowledge: Knowledge) -> GateResponse:
    return knowledge.gate(actor, fault_id)


@router.post("/faults/{fault_id}/submit-review", response_model=FaultResponse)
def submit_review(actor: Writer, fault_id: uuid.UUID, knowledge: Knowledge) -> FaultResponse:
    return knowledge.submit_review(actor, fault_id)


@router.post("/faults/{fault_id}/review", response_model=FaultResponse)
def review_fault(
    actor: Reviewer, fault_id: uuid.UUID, data: ReviewRequest, knowledge: Knowledge
) -> FaultResponse:
    return knowledge.review(actor, fault_id, data)


@router.post("/faults/{fault_id}/publish", response_model=FaultResponse)
def publish_fault(
    actor: Writer,
    fault_id: uuid.UUID,
    knowledge: Knowledge,
    data: PublishRequest | None = None,
) -> FaultResponse:
    return knowledge.publish(actor, fault_id, data.notes if data else None)


@router.post("/faults/{fault_id}/deprecate", response_model=FaultResponse)
def deprecate_fault(
    actor: Writer, fault_id: uuid.UUID, data: DeprecateRequest, knowledge: Knowledge
) -> FaultResponse:
    return knowledge.deprecate(actor, fault_id, data.reason)


@router.post("/faults/{fault_id}/new-draft", response_model=FaultResponse)
def new_draft(actor: Writer, fault_id: uuid.UUID, knowledge: Knowledge) -> FaultResponse:
    return knowledge.new_draft(actor, fault_id)


@router.get("/faults/{fault_id}/reviews", response_model=list[ReviewResponse])
def list_reviews(actor: Editor, fault_id: uuid.UUID, knowledge: Knowledge) -> list[ReviewResponse]:
    return [ReviewResponse.model_validate(r) for r in knowledge.reviews(actor, fault_id)]


@router.get("/faults/{fault_id}/versions", response_model=list[VersionResponse])
def list_versions(
    actor: Editor, fault_id: uuid.UUID, knowledge: Knowledge
) -> list[VersionResponse]:
    return knowledge.versions(actor, fault_id)


@router.get("/releases", response_model=Page[ReleaseResponse])
def list_releases(actor: Editor, knowledge: Knowledge, page: Paging) -> Page[ReleaseResponse]:
    rows, total = knowledge.releases(actor, page.limit, page.offset)
    return page.wrap([ReleaseResponse.model_validate(row) for row in rows], total)


@router.post("/match", response_model=MatchResponse)
def match_knowledge(actor: Editor, data: MatchRequest, knowledge: Knowledge) -> MatchResponse:
    return knowledge.match(actor, data)
