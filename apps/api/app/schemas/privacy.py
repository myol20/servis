from typing import Literal

from app.schemas.auth import Password, StrictRequest


class AccountDeletionRequest(StrictRequest):
    password: Password
    confirmation: Literal["HESABIMI SIL"]
