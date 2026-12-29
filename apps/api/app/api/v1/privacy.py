from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import JSONResponse

from app.api.deps import AppSettings, Privacy, require_role
from app.models import RoleName, User
from app.schemas.privacy import AccountDeletionRequest

router = APIRouter(prefix="/privacy", tags=["privacy"])

AccountHolder = Annotated[User, Depends(require_role(*RoleName))]


@router.get("/export", response_class=JSONResponse)
def export_data(user: AccountHolder, privacy: Privacy) -> JSONResponse:
    payload: dict[str, Any] = privacy.export(user)
    return JSONResponse(
        payload,
        headers={
            "Content-Disposition": 'attachment; filename="verilerim.json"',
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/account-deletion", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    data: AccountDeletionRequest,
    response: Response,
    user: AccountHolder,
    privacy: Privacy,
    settings: AppSettings,
) -> None:
    privacy.delete_account(user, data.password.get_secret_value())
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
    )
