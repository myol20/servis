import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from fastapi.concurrency import run_in_threadpool

from app.api.deps import (
    AppSettings,
    Diagnostics,
    Evaluations,
    Paging,
    owned_resource,
    rate_limited,
    require_role,
)
from app.models import DiagnosticCase, RoleName, User
from app.schemas.diagnosis import EvaluateRequest, EvaluationResponse
from app.schemas.diagnostic import (
    AttachmentConsentUpdate,
    AttachmentResponse,
    CaseCreate,
    CaseResponse,
    CaseSummary,
    CaseUpdate,
    DownloadUrlResponse,
    SymptomCatalog,
    SymptomsAdd,
    TriageRequest,
    TriageResponse,
)
from app.schemas.vehicle import Page
from app.services.attachments import too_large

router = APIRouter(prefix="/diagnostic-cases", tags=["diagnostic-cases"])

Owner = Annotated[User, Depends(require_role(RoleName.VEHICLE_OWNER))]
Writer = Annotated[
    User,
    Depends(rate_limited("case_write", "case_writes_max_per_user", RoleName.VEHICLE_OWNER)),
]
Uploader = Annotated[
    User,
    Depends(
        rate_limited("attachment_upload", "attachment_uploads_max_per_user", RoleName.VEHICLE_OWNER)
    ),
]
OwnedCase = Annotated[
    DiagnosticCase, Depends(owned_resource(DiagnosticCase, "case_id", RoleName.VEHICLE_OWNER))
]


async def _read_limited(request: Request, limit: int) -> bytes:
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise too_large(limit)
    buffer = bytearray()
    async for chunk in request.stream():
        buffer.extend(chunk)
        if len(buffer) > limit:
            raise too_large(limit)
    return bytes(buffer)


@router.get("/symptom-catalog", response_model=SymptomCatalog)
def symptom_catalog(user: Owner, cases: Diagnostics) -> SymptomCatalog:
    return cases.catalog()


@router.get("", response_model=Page[CaseSummary])
def list_cases(
    user: Owner, cases: Diagnostics, page: Paging, vehicle_id: uuid.UUID | None = None
) -> Page[CaseSummary]:
    rows, total = cases.list_cases(user, vehicle_id, page.limit, page.offset)
    return page.wrap([CaseSummary.model_validate(row) for row in rows], total)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=CaseResponse)
def create_case(user: Writer, data: CaseCreate, cases: Diagnostics) -> CaseResponse:
    return cases.create(user, data)


@router.get("/{case_id}", response_model=CaseResponse)
def read_case(case: OwnedCase, user: Owner, cases: Diagnostics) -> CaseResponse:
    return cases.read(user, case)


@router.patch("/{case_id}", response_model=CaseResponse)
def update_case(
    case: OwnedCase, user: Writer, data: CaseUpdate, cases: Diagnostics
) -> CaseResponse:
    return cases.update(user, case, data)


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(case: OwnedCase, user: Writer, cases: Diagnostics) -> None:
    cases.delete(user, case)


@router.post("/{case_id}/symptoms", response_model=CaseResponse)
def add_symptoms(
    case: OwnedCase, user: Writer, data: SymptomsAdd, cases: Diagnostics
) -> CaseResponse:
    return cases.add_symptoms(user, case, data.symptoms)


@router.get("/{case_id}/triage", response_model=TriageResponse)
def read_triage(case: OwnedCase, user: Owner, cases: Diagnostics) -> TriageResponse:
    return cases.triage_result(user, case)


@router.post("/{case_id}/triage", response_model=TriageResponse)
def run_triage(
    case: OwnedCase, user: Writer, cases: Diagnostics, data: TriageRequest | None = None
) -> TriageResponse:
    return cases.run_triage(user, case, data.answers if data else {})


@router.post("/{case_id}/evaluate", response_model=EvaluationResponse)
def evaluate_case(
    case: OwnedCase,
    user: Writer,
    evaluations: Evaluations,
    data: EvaluateRequest | None = None,
) -> EvaluationResponse:
    return evaluations.evaluate(user, case, data or EvaluateRequest())


@router.get("/{case_id}/attachments", response_model=list[AttachmentResponse])
def list_attachments(case: OwnedCase, user: Owner, cases: Diagnostics) -> list[AttachmentResponse]:
    return [AttachmentResponse.model_validate(a) for a in cases.attachments(user, case)]


@router.post(
    "/{case_id}/attachments",
    status_code=status.HTTP_201_CREATED,
    response_model=AttachmentResponse,
)
async def upload_attachment(
    case: OwnedCase,
    user: Uploader,
    request: Request,
    settings: AppSettings,
    cases: Diagnostics,
    extension: Annotated[str, Header(alias="X-File-Extension", min_length=1, max_length=10)],
    consent: Annotated[bool, Query()] = False,
) -> AttachmentResponse:
    """The request body is the raw file; ``Content-Type`` declares its media type."""
    content = await _read_limited(request, settings.attachment_max_bytes)
    content_type = request.headers.get("content-type", "")
    attachment = await run_in_threadpool(
        cases.upload, user, case, content, content_type, extension, consent
    )
    return AttachmentResponse.model_validate(attachment)


@router.patch("/{case_id}/attachments/{attachment_id}", response_model=AttachmentResponse)
def update_attachment_consent(
    case: OwnedCase,
    user: Writer,
    attachment_id: uuid.UUID,
    data: AttachmentConsentUpdate,
    cases: Diagnostics,
) -> AttachmentResponse:
    return AttachmentResponse.model_validate(
        cases.set_consent(user, case, attachment_id, data.consent_status)
    )


@router.delete("/{case_id}/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment(
    case: OwnedCase, user: Writer, attachment_id: uuid.UUID, cases: Diagnostics
) -> None:
    cases.delete_attachment(user, case, attachment_id)


@router.post(
    "/{case_id}/attachments/{attachment_id}/download-url", response_model=DownloadUrlResponse
)
def create_download_url(
    case: OwnedCase, user: Writer, attachment_id: uuid.UUID, cases: Diagnostics
) -> DownloadUrlResponse:
    return cases.download_url(user, case, attachment_id)


@router.get("/{case_id}/attachments/{attachment_id}/content", response_class=Response)
def download_attachment(
    case: OwnedCase,
    user: Owner,
    attachment_id: uuid.UUID,
    cases: Diagnostics,
    expires: Annotated[int, Query(ge=0)],
    signature: Annotated[str, Query(min_length=1, max_length=128)],
) -> Response:
    content, media_type, filename = cases.download(user, case, attachment_id, expires, signature)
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
