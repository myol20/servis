import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, Response, status
from fastapi.concurrency import run_in_threadpool

from app.api.deps import (
    Appointments,
    AppSettings,
    Paging,
    ServiceNetwork,
    owned_resource,
    rate_limited,
    require_role,
)
from app.api.v1.diagnostic_cases import _read_limited
from app.models import RoleName, ServiceApplication, ServiceBranch, User
from app.models.enums import ApplicationStatus, DocumentType
from app.schemas.service import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationReview,
    AppointmentDecision,
    BranchAppointment,
    BranchUpdate,
    DocumentResponse,
    ManagedBranch,
    PhoneCode,
    PhoneVerificationResponse,
    SponsorshipUpdate,
)
from app.schemas.vehicle import Page

router = APIRouter(tags=["service-management"])

Manager = Annotated[User, Depends(require_role(RoleName.SERVICE_MANAGER))]
ManagerWriter = Annotated[
    User,
    Depends(rate_limited("service_write", "service_writes_max_per_user", RoleName.SERVICE_MANAGER)),
]
Uploader = Annotated[
    User,
    Depends(
        rate_limited(
            "service_document_upload",
            "attachment_uploads_max_per_user",
            RoleName.SERVICE_MANAGER,
        )
    ),
]
Admin = Annotated[User, Depends(require_role(RoleName.PLATFORM_ADMIN))]
AdminWriter = Annotated[
    User,
    Depends(rate_limited("service_write", "service_writes_max_per_user", RoleName.PLATFORM_ADMIN)),
]
DocumentReader = Annotated[
    User, Depends(require_role(RoleName.SERVICE_MANAGER, RoleName.PLATFORM_ADMIN))
]
OwnedBranch = Annotated[
    ServiceBranch, Depends(owned_resource(ServiceBranch, "branch_id", RoleName.SERVICE_MANAGER))
]
OwnedApplication = Annotated[
    ServiceApplication,
    Depends(owned_resource(ServiceApplication, "application_id", RoleName.SERVICE_MANAGER)),
]

BASE = "/service-management"


@router.get(f"{BASE}/branches", response_model=Page[ManagedBranch])
def list_branches(user: Manager, network: ServiceNetwork, page: Paging) -> Page[ManagedBranch]:
    return page.wrap(*network.branches(user, page.limit, page.offset))


@router.get(f"{BASE}/branches/{{branch_id}}", response_model=ManagedBranch)
def read_branch(branch: OwnedBranch, user: Manager, network: ServiceNetwork) -> ManagedBranch:
    return network.branch(user, branch)


@router.patch(f"{BASE}/branches/{{branch_id}}", response_model=ManagedBranch)
def update_branch(
    branch: OwnedBranch, user: ManagerWriter, data: BranchUpdate, network: ServiceNetwork
) -> ManagedBranch:
    return network.update_branch(user, branch, data)


@router.post(
    f"{BASE}/branches/{{branch_id}}/phone-verification",
    status_code=status.HTTP_201_CREATED,
    response_model=PhoneVerificationResponse,
)
def send_phone_code(
    branch: OwnedBranch, user: ManagerWriter, network: ServiceNetwork
) -> PhoneVerificationResponse:
    return network.send_phone_code(user, branch)


@router.post(
    f"{BASE}/branches/{{branch_id}}/phone-verification/confirm",
    response_model=PhoneVerificationResponse,
)
def confirm_phone(
    branch: OwnedBranch, user: ManagerWriter, data: PhoneCode, network: ServiceNetwork
) -> PhoneVerificationResponse:
    return network.confirm_phone(user, branch, data.code)


@router.get(f"{BASE}/branches/{{branch_id}}/appointments", response_model=Page[BranchAppointment])
def branch_appointments(
    branch: OwnedBranch, user: Manager, appointments: Appointments, page: Paging
) -> Page[BranchAppointment]:
    return page.wrap(*appointments.for_branch(user, branch, page.limit, page.offset))


@router.patch(
    f"{BASE}/branches/{{branch_id}}/appointments/{{appointment_id}}",
    response_model=BranchAppointment,
)
def decide_appointment(
    branch: OwnedBranch,
    user: ManagerWriter,
    appointment_id: uuid.UUID,
    data: AppointmentDecision,
    appointments: Appointments,
) -> BranchAppointment:
    return appointments.decide(user, branch, appointment_id, data)


@router.get(f"{BASE}/applications", response_model=Page[ApplicationResponse])
def list_applications(
    user: Manager, network: ServiceNetwork, page: Paging
) -> Page[ApplicationResponse]:
    return page.wrap(*network.applications(user, page.limit, page.offset))


@router.post(
    f"{BASE}/applications",
    status_code=status.HTTP_201_CREATED,
    response_model=ApplicationResponse,
)
def submit_application(
    user: ManagerWriter, data: ApplicationCreate, network: ServiceNetwork
) -> ApplicationResponse:
    return network.submit(user, data)


@router.get(f"{BASE}/applications/{{application_id}}", response_model=ApplicationResponse)
def read_application(
    application: OwnedApplication, user: Manager, network: ServiceNetwork
) -> ApplicationResponse:
    return network.application(user, application)


@router.post(
    f"{BASE}/applications/{{application_id}}/documents",
    status_code=status.HTTP_201_CREATED,
    response_model=DocumentResponse,
)
async def upload_document(
    application: OwnedApplication,
    user: Uploader,
    request: Request,
    settings: AppSettings,
    network: ServiceNetwork,
    document_type: DocumentType,
    extension: Annotated[str, Header(alias="X-File-Extension", min_length=1, max_length=10)],
) -> DocumentResponse:
    """The request body is the raw file; ``Content-Type`` declares its media type."""
    content = await _read_limited(request, settings.attachment_max_bytes)
    document = await run_in_threadpool(
        network.upload_document,
        user,
        application,
        document_type,
        content,
        request.headers.get("content-type", ""),
        extension,
    )
    return DocumentResponse.model_validate(document)


@router.get(
    f"{BASE}/applications/{{application_id}}/documents/{{document_id}}/content",
    response_class=Response,
)
def download_document(
    application_id: uuid.UUID,
    document_id: uuid.UUID,
    user: DocumentReader,
    network: ServiceNetwork,
) -> Response:
    content, media_type, filename = network.download_document(user, application_id, document_id)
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


@router.get("/admin/service-applications", response_model=Page[ApplicationResponse])
def review_queue(
    user: Admin,
    network: ServiceNetwork,
    page: Paging,
    status: ApplicationStatus | None = None,
) -> Page[ApplicationResponse]:
    return page.wrap(*network.review_queue(user, status, page.limit, page.offset))


@router.patch("/admin/service-applications/{application_id}", response_model=ApplicationResponse)
def review_application(
    application_id: uuid.UUID, user: AdminWriter, data: ApplicationReview, network: ServiceNetwork
) -> ApplicationResponse:
    return network.review(user, application_id, data)


@router.patch("/admin/service-branches/{branch_id}/sponsorship", response_model=ManagedBranch)
def set_sponsorship(
    branch_id: uuid.UUID, user: AdminWriter, data: SponsorshipUpdate, network: ServiceNetwork
) -> ManagedBranch:
    return network.set_sponsorship(user, branch_id, data.is_sponsored)
