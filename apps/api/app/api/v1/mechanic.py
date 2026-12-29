import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool

from app.api.deps import (
    AppSettings,
    Handover,
    Mechanics,
    Paging,
    owned_resource,
    rate_limited,
    require_role,
)
from app.api.v1.diagnostic_cases import _read_limited
from app.models import DiagnosticCase, RoleName, ServiceBranch, User, VerificationStatus
from app.models.enums import MechanicDocumentType
from app.schemas.diagnostic import DownloadUrlResponse
from app.schemas.mechanic import (
    AssignmentAction,
    AssignmentCreate,
    BranchMechanicLink,
    BranchMechanicResponse,
    FaultOption,
    ManagedAssignment,
    MechanicCase,
    MechanicCaseSummary,
    MechanicDocumentResponse,
    MechanicProfile,
    MechanicProfileInput,
    MechanicReview,
    MessageCreate,
    MessageResponse,
    OutcomeDecision,
    OwnerAssignment,
    RepairOutcomeCreate,
    RepairOutcomeResponse,
    ShareUpdate,
)
from app.schemas.service import AppointmentDecision
from app.schemas.vehicle import Page


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(tags=["mechanic"], dependencies=[Depends(_no_store)])


def _writer(role: RoleName) -> object:
    return Depends(rate_limited("mechanic_write", "mechanic_writes_max_per_user", role))


Mechanic = Annotated[User, Depends(require_role(RoleName.MECHANIC))]
MechanicWriter = Annotated[User, _writer(RoleName.MECHANIC)]
Owner = Annotated[User, Depends(require_role(RoleName.VEHICLE_OWNER))]
OwnerWriter = Annotated[User, _writer(RoleName.VEHICLE_OWNER)]
Manager = Annotated[User, Depends(require_role(RoleName.SERVICE_MANAGER))]
ManagerWriter = Annotated[User, _writer(RoleName.SERVICE_MANAGER)]
Admin = Annotated[User, Depends(require_role(RoleName.PLATFORM_ADMIN))]
AdminWriter = Annotated[User, _writer(RoleName.PLATFORM_ADMIN)]
Uploader = Annotated[
    User,
    Depends(
        rate_limited(
            "mechanic_document_upload", "attachment_uploads_max_per_user", RoleName.MECHANIC
        )
    ),
]
DocumentReader = Annotated[User, Depends(require_role(RoleName.MECHANIC, RoleName.PLATFORM_ADMIN))]
OwnedBranch = Annotated[
    ServiceBranch, Depends(owned_resource(ServiceBranch, "branch_id", RoleName.SERVICE_MANAGER))
]
OwnedCase = Annotated[
    DiagnosticCase, Depends(owned_resource(DiagnosticCase, "case_id", RoleName.VEHICLE_OWNER))
]

BRANCH = "/service-management/branches/{branch_id}"
OWNED = "/diagnostic-cases/{case_id}/assignments"
CASE = "/mechanic/cases/{case_id}"


def _file(content: bytes, media_type: str, filename: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Referrer-Policy": "no-referrer",
        },
    )


# Mechanic profile


@router.get("/mechanic/profile", response_model=MechanicProfile)
def read_profile(user: Mechanic, mechanics: Mechanics) -> MechanicProfile:
    return mechanics.profile(user)


@router.post("/mechanic/profile", response_model=MechanicProfile)
def save_profile(
    user: MechanicWriter, data: MechanicProfileInput, mechanics: Mechanics
) -> MechanicProfile:
    return mechanics.save_profile(user, data)


@router.post(
    "/mechanic/documents",
    status_code=status.HTTP_201_CREATED,
    response_model=MechanicDocumentResponse,
)
async def upload_document(
    user: Uploader,
    request: Request,
    settings: AppSettings,
    mechanics: Mechanics,
    document_type: MechanicDocumentType,
    extension: Annotated[str, Header(alias="X-File-Extension", min_length=1, max_length=10)],
) -> MechanicDocumentResponse:
    """The request body is the raw file; ``Content-Type`` declares its media type."""
    content = await _read_limited(request, settings.attachment_max_bytes)
    document = await run_in_threadpool(
        mechanics.upload_document,
        user,
        document_type,
        content,
        request.headers.get("content-type", ""),
        extension,
    )
    return MechanicDocumentResponse.model_validate(document)


@router.get("/mechanics/{mechanic_id}/documents/{document_id}/content", response_class=Response)
def download_document(
    mechanic_id: uuid.UUID, document_id: uuid.UUID, user: DocumentReader, mechanics: Mechanics
) -> Response:
    return _file(*mechanics.download_document(user, mechanic_id, document_id))


@router.get("/admin/mechanics", response_model=Page[MechanicProfile])
def review_queue(
    user: Admin,
    mechanics: Mechanics,
    page: Paging,
    status: VerificationStatus | None = None,
) -> Page[MechanicProfile]:
    return page.wrap(*mechanics.review_queue(user, status, page.limit, page.offset))


@router.patch("/admin/mechanics/{mechanic_id}", response_model=MechanicProfile)
def review_mechanic(
    mechanic_id: uuid.UUID, user: AdminWriter, data: MechanicReview, mechanics: Mechanics
) -> MechanicProfile:
    return mechanics.review(user, mechanic_id, data)


# Service manager


@router.get(f"{BRANCH}/mechanics", response_model=Page[BranchMechanicResponse])
def branch_mechanics(
    branch: OwnedBranch, user: Manager, mechanics: Mechanics, page: Paging
) -> Page[BranchMechanicResponse]:
    return page.wrap(*mechanics.branch_members(user, branch, page.limit, page.offset))


@router.post(
    f"{BRANCH}/mechanics",
    status_code=status.HTTP_201_CREATED,
    response_model=BranchMechanicResponse,
)
def link_mechanic(
    branch: OwnedBranch, user: ManagerWriter, data: BranchMechanicLink, mechanics: Mechanics
) -> BranchMechanicResponse:
    return mechanics.link(user, branch, data.email)


@router.delete(f"{BRANCH}/mechanics/{{mechanic_id}}", status_code=status.HTTP_204_NO_CONTENT)
def unlink_mechanic(
    branch: OwnedBranch, user: ManagerWriter, mechanic_id: uuid.UUID, mechanics: Mechanics
) -> None:
    mechanics.unlink(user, branch, mechanic_id)


@router.post(
    f"{BRANCH}/appointments/{{appointment_id}}/assignments",
    status_code=status.HTTP_201_CREATED,
    response_model=ManagedAssignment,
)
def assign_case(
    branch: OwnedBranch,
    user: ManagerWriter,
    appointment_id: uuid.UUID,
    data: AssignmentCreate,
    handover: Handover,
) -> ManagedAssignment:
    return handover.assign(user, branch, appointment_id, data.mechanic_id)


@router.get(f"{BRANCH}/assignments", response_model=Page[ManagedAssignment])
def branch_assignments(
    branch: OwnedBranch, user: Manager, handover: Handover, page: Paging
) -> Page[ManagedAssignment]:
    return page.wrap(*handover.branch_assignments(user, branch, page.limit, page.offset))


@router.post(f"{BRANCH}/assignments/{{assignment_id}}/cancel", response_model=ManagedAssignment)
def cancel_assignment(
    branch: OwnedBranch, user: ManagerWriter, assignment_id: uuid.UUID, handover: Handover
) -> ManagedAssignment:
    return handover.cancel_assignment(user, branch, assignment_id)


# Vehicle owner


@router.get(OWNED, response_model=list[OwnerAssignment])
def owner_assignments(case: OwnedCase, user: Owner, handover: Handover) -> list[OwnerAssignment]:
    return handover.owner_assignments(user, case)


@router.post(f"{OWNED}/{{assignment_id}}/shares", response_model=OwnerAssignment)
def update_shares(
    case: OwnedCase,
    user: OwnerWriter,
    assignment_id: uuid.UUID,
    data: ShareUpdate,
    handover: Handover,
) -> OwnerAssignment:
    return handover.update_shares(user, case, assignment_id, data)


@router.get(f"{OWNED}/{{assignment_id}}/messages", response_model=Page[MessageResponse])
def owner_messages(
    case: OwnedCase, user: Owner, assignment_id: uuid.UUID, handover: Handover, page: Paging
) -> Page[MessageResponse]:
    return page.wrap(*handover.owner_messages(user, case, assignment_id, page.limit, page.offset))


@router.post(
    f"{OWNED}/{{assignment_id}}/messages",
    status_code=status.HTTP_201_CREATED,
    response_model=MessageResponse,
)
def owner_send(
    case: OwnedCase,
    user: Owner,
    assignment_id: uuid.UUID,
    data: MessageCreate,
    handover: Handover,
) -> MessageResponse:
    return handover.owner_send(user, case, assignment_id, data)


@router.post(f"{OWNED}/{{assignment_id}}/repair-outcome/decision", response_model=OwnerAssignment)
def decide_outcome(
    case: OwnedCase,
    user: OwnerWriter,
    assignment_id: uuid.UUID,
    data: OutcomeDecision,
    handover: Handover,
) -> OwnerAssignment:
    return handover.decide_outcome(user, case, assignment_id, data)


# Mechanic cases


@router.get("/mechanic/cases", response_model=Page[MechanicCaseSummary])
def inbox(user: Mechanic, handover: Handover, page: Paging) -> Page[MechanicCaseSummary]:
    return page.wrap(*handover.inbox(user, page.limit, page.offset))


@router.get(CASE, response_model=MechanicCase)
def read_case(case_id: uuid.UUID, user: Mechanic, handover: Handover) -> MechanicCase:
    return handover.read(user, case_id)


@router.patch(CASE, response_model=MechanicCase | None)
def act_on_case(
    case_id: uuid.UUID, user: MechanicWriter, data: AssignmentAction, handover: Handover
) -> MechanicCase | None:
    return handover.act(user, case_id, data)


@router.patch(f"{CASE}/appointment", response_model=MechanicCase | None)
def decide_appointment(
    case_id: uuid.UUID, user: MechanicWriter, data: AppointmentDecision, handover: Handover
) -> MechanicCase | None:
    return handover.decide_appointment(user, case_id, data)


@router.post(
    f"{CASE}/attachments/{{attachment_id}}/download-url", response_model=DownloadUrlResponse
)
def attachment_url(
    case_id: uuid.UUID, attachment_id: uuid.UUID, user: MechanicWriter, handover: Handover
) -> DownloadUrlResponse:
    return handover.attachment_url(user, case_id, attachment_id)


@router.get(f"{CASE}/attachments/{{attachment_id}}/content", response_class=Response)
def download_attachment(
    case_id: uuid.UUID,
    attachment_id: uuid.UUID,
    user: Mechanic,
    handover: Handover,
    expires: Annotated[int, Query(ge=0)],
    signature: Annotated[str, Query(min_length=1, max_length=128)],
) -> Response:
    return _file(*handover.download_attachment(user, case_id, attachment_id, expires, signature))


@router.get(f"{CASE}/messages", response_model=Page[MessageResponse])
def mechanic_messages(
    case_id: uuid.UUID, user: Mechanic, handover: Handover, page: Paging
) -> Page[MessageResponse]:
    return page.wrap(*handover.mechanic_messages(user, case_id, page.limit, page.offset))


@router.post(
    f"{CASE}/messages", status_code=status.HTTP_201_CREATED, response_model=MessageResponse
)
def mechanic_send(
    case_id: uuid.UUID, user: Mechanic, data: MessageCreate, handover: Handover
) -> MessageResponse:
    return handover.mechanic_send(user, case_id, data)


@router.get(f"{CASE}/fault-options", response_model=list[FaultOption])
def fault_options(case_id: uuid.UUID, user: Mechanic, handover: Handover) -> list[FaultOption]:
    return handover.fault_options(user, case_id)


@router.post(
    f"{CASE}/repair-outcome",
    status_code=status.HTTP_201_CREATED,
    response_model=RepairOutcomeResponse,
)
def record_outcome(
    case_id: uuid.UUID, user: MechanicWriter, data: RepairOutcomeCreate, handover: Handover
) -> RepairOutcomeResponse:
    return handover.record_outcome(user, case_id, data)
