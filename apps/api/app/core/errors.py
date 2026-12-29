from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import request_id_var
from app.schemas.error import ErrorResponse

_DEFAULT_MESSAGES = {
    400: "Geçersiz istek.",
    401: "Kimlik doğrulaması gerekiyor.",
    403: "Bu işlem için yetkiniz yok.",
    404: "Kaynak bulunamadı.",
    405: "Bu HTTP yöntemi desteklenmiyor.",
    409: "İstek mevcut kayıtla çakışıyor.",
    422: "Gönderilen veriler doğrulanamadı.",
    429: "Çok fazla istek gönderildi. Lütfen daha sonra tekrar deneyin.",
    500: "Beklenmeyen bir hata oluştu.",
    503: "Hizmet geçici olarak kullanılamıyor.",
}


class AppError(Exception):
    """Domain error raised by services and rendered in the standard format."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.headers = headers


def unauthorized(message: str = _DEFAULT_MESSAGES[401], code: str = "unauthorized") -> AppError:
    return AppError(code, message, 401)


def forbidden(message: str = _DEFAULT_MESSAGES[403], code: str = "forbidden") -> AppError:
    return AppError(code, message, 403)


def not_found() -> AppError:
    return AppError("not_found", _DEFAULT_MESSAGES[404], 404)


def too_many_requests(retry_after: int) -> AppError:
    return AppError(
        "too_many_requests",
        _DEFAULT_MESSAGES[429],
        429,
        headers={"Retry-After": str(max(1, retry_after))},
    )


def error_response(
    status_code: int,
    code: str,
    message: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(code=code, message=message, request_id=request_id_var.get() or "")
    return JSONResponse(status_code=status_code, content=body.model_dump(), headers=headers)


def internal_error_response() -> JSONResponse:
    return error_response(500, "internal_error", _DEFAULT_MESSAGES[500])


async def _app_error_handler(_: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, AppError):
        return internal_error_response()
    return error_response(exc.status_code, exc.code, exc.message, exc.headers)


async def _http_error_handler(_: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, StarletteHTTPException):
        return internal_error_response()
    try:
        status = HTTPStatus(exc.status_code)
        code = status.name.lower()
        phrase = status.phrase
    except ValueError:
        code, phrase = "http_error", ""
    message = _DEFAULT_MESSAGES.get(exc.status_code, "İstek işlenemedi.")
    if isinstance(exc.detail, str) and exc.detail and exc.detail != phrase:
        message = exc.detail
    return error_response(exc.status_code, code, message, exc.headers)


async def _validation_error_handler(_: Request, exc: Exception) -> JSONResponse:
    # Input values are deliberately not echoed back.
    return error_response(422, "validation_error", _DEFAULT_MESSAGES[422])


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
