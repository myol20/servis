import logging
import re
import time
import uuid
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import error_response, internal_error_response
from app.core.logging import request_id_var

REQUEST_ID_HEADER = "X-Request-ID"
_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")

logger = logging.getLogger("app.request")


def _resolve_request_id(scope: Scope) -> str:
    incoming = Headers(scope=scope).get(REQUEST_ID_HEADER)
    if incoming and _VALID_REQUEST_ID.fullmatch(incoming):
        return incoming
    return uuid.uuid4().hex


API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
# Swagger UI and ReDoc load their assets from a CDN; only served in development/test.
DOCS_CSP = (
    "default-src 'none'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
    "font-src https://fonts.gstatic.com; img-src 'self' data: https://fastapi.tiangolo.com "
    "https://cdn.redoc.ly; connect-src 'self'; worker-src blob:; frame-ancestors 'none'"
)
_DOCS_PATHS = frozenset({"/docs", "/docs/oauth2-redirect", "/redoc"})


def security_headers(hsts_max_age: int) -> dict[str, str]:
    headers = {
        "Content-Security-Policy": API_CSP,
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cross-Origin-Opener-Policy": "same-origin",
        "Cache-Control": "no-store",
    }
    if hsts_max_age > 0:
        headers["Strict-Transport-Security"] = f"max-age={hsts_max_age}; includeSubDomains"
    return headers


class RequestContextMiddleware:
    """Assigns a request id, logs the request and renders unhandled errors."""

    def __init__(self, app: ASGIApp, hsts_max_age: int = 31_536_000) -> None:
        self.app = app
        self._security = security_headers(hsts_max_age)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _resolve_request_id(scope)
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status_code = 500
        response_started = False

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status_code = message["status"]
                headers = MutableHeaders(scope=message)
                headers[REQUEST_ID_HEADER] = request_id
                for name, value in self._security.items():
                    if name not in headers:
                        headers[name] = value
                if scope["path"] in _DOCS_PATHS and status_code == 200:
                    headers["Content-Security-Policy"] = DOCS_CSP
            await send(message)

        try:
            try:
                await self.app(scope, receive, send_with_request_id)
            except Exception:
                logger.exception("unhandled_exception")
                if response_started:
                    raise
                await internal_error_response()(scope, receive, send_with_request_id)
            logger.info(
                "http_request",
                extra={
                    "method": scope["method"],
                    "path": scope["path"],
                    "status_code": status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )
        finally:
            request_id_var.reset(token)


_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


class CsrfOriginMiddleware:
    """Rejects state-changing browser requests coming from untrusted origins."""

    def __init__(self, app: ASGIApp, allowed_origins: list[str]) -> None:
        self.app = app
        self._allowed = frozenset(origin.rstrip("/") for origin in allowed_origins)

    def _is_trusted(self, scope: Scope) -> bool:
        headers = Headers(scope=scope)
        origin = headers.get("origin")
        own_origin = f"{scope.get('scheme', 'http')}://{headers.get('host', '')}"
        if origin is None:
            if headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
                return False
            referer = headers.get("referer")
            if referer is None:
                return True
            try:
                parts = urlsplit(referer)
            except ValueError:
                return False
            source = f"{parts.scheme}://{parts.netloc}"
            return source in self._allowed or source == own_origin
        return origin in self._allowed or origin == own_origin

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] not in _SAFE_METHODS
            and not self._is_trusted(scope)
        ):
            response = error_response(403, "csrf_rejected", "İstek kaynağı doğrulanamadı.")
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
