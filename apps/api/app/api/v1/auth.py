from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import AppSettings, Auth, ClientIp, CurrentSession, SessionToken, require_role
from app.core.config import Settings
from app.models import RoleName, User, UserStatus
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UserResponse,
)
from app.services.access import get_owned_or_404

router = APIRouter(prefix="/auth", tags=["auth"])

AnyUser = Annotated[User, Depends(require_role(*RoleName))]

REGISTER_MESSAGE = (
    "Kayıt isteğiniz alındı. Bilgileriniz uygunsa hesabınız oluşturuldu; "
    "giriş yapabilir veya parolanızı sıfırlayabilirsiniz."
)
RESET_REQUEST_MESSAGE = (
    "Bu e-posta adresiyle ilişkili bir hesap varsa parola sıfırlama bağlantısı gönderildi."
)


def to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        status=UserStatus(user.status),
        roles=sorted(RoleName(role) for role in user.roles),
    )


def _set_session_cookie(response: Response, settings: Settings, token: str) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_minutes * 60,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
    )


@router.post("/register", status_code=status.HTTP_202_ACCEPTED, response_model=MessageResponse)
def register(data: RegisterRequest, auth: Auth, client_ip: ClientIp) -> MessageResponse:
    auth.register(data, client_ip)
    return MessageResponse(message=REGISTER_MESSAGE)


@router.post("/login", response_model=UserResponse)
def login(
    data: LoginRequest,
    response: Response,
    auth: Auth,
    settings: AppSettings,
    client_ip: ClientIp,
    previous_token: SessionToken,
) -> UserResponse:
    result = auth.login(data.email, data.password.get_secret_value(), client_ip, previous_token)
    _set_session_cookie(response, settings, result.token)
    return to_user_response(result.user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    auth: Auth,
    settings: AppSettings,
    session: CurrentSession,
    user: AnyUser,
) -> None:
    auth.logout(session, user)
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
    )


@router.get("/me", response_model=UserResponse)
def me(session: CurrentSession, user: AnyUser) -> UserResponse:
    return to_user_response(get_owned_or_404(session, user).user)


@router.post(
    "/forgot-password", status_code=status.HTTP_202_ACCEPTED, response_model=MessageResponse
)
def forgot_password(
    data: ForgotPasswordRequest, auth: Auth, client_ip: ClientIp
) -> MessageResponse:
    auth.forgot_password(data.email, client_ip)
    return MessageResponse(message=RESET_REQUEST_MESSAGE)


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(data: ResetPasswordRequest, auth: Auth, client_ip: ClientIp) -> None:
    auth.reset_password(
        data.token.get_secret_value(), data.new_password.get_secret_value(), client_ip
    )
