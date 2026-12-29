import uuid
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, SecretStr

from app.core.security import PASSWORD_MAX_LENGTH, normalize_email
from app.models.enums import RoleName, UserStatus

Email = Annotated[EmailStr, Field(max_length=254), AfterValidator(normalize_email)]
Password = Annotated[SecretStr, Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)]


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


class RegisterRequest(StrictRequest):
    name: Annotated[str, Field(min_length=1, max_length=120, pattern=r"\S")]
    email: Email
    password: Password
    phone: Annotated[str | None, Field(pattern=r"^\+?[0-9 ()-]{7,20}$")] = None


class LoginRequest(StrictRequest):
    email: Email
    password: Password


class ForgotPasswordRequest(StrictRequest):
    email: Email


class ResetPasswordRequest(StrictRequest):
    token: Annotated[SecretStr, Field(min_length=1, max_length=256)]
    new_password: Password


class MessageResponse(BaseModel):
    message: str


class UserResponse(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    status: UserStatus
    roles: list[RoleName]
    # True while this session still has to complete the second factor.
    mfa_pending: bool = False


MfaCode = Annotated[SecretStr, Field(min_length=6, max_length=32)]


class MfaEnrollRequest(StrictRequest):
    password: Password


class MfaCodeRequest(StrictRequest):
    code: MfaCode


class MfaStatusResponse(BaseModel):
    required: bool
    enabled: bool
    verified: bool


class MfaEnrollResponse(BaseModel):
    secret: str
    otpauth_uri: str


class MfaConfirmResponse(BaseModel):
    recovery_codes: list[str]


class RoleGrantRequest(StrictRequest):
    role: RoleName


class UserStatusRequest(StrictRequest):
    status: UserStatus
