import json
import logging
import urllib.request
from typing import Protocol
from urllib.parse import urlsplit

from pydantic import ValidationError

from app.core.config import Settings
from app.schemas.vehicle import VinSuggestion

logger = logging.getLogger(__name__)

_MAX_RESPONSE_BYTES = 64 * 1024


class VinDecoderError(Exception):
    """The decoder provider failed; the message never contains the VIN."""


class VinDecoder(Protocol):
    @property
    def enabled(self) -> bool: ...

    def decode(self, vin: str) -> VinSuggestion | None: ...


class NullVinDecoder:
    """Default decoder (ADR-005): nothing is sent anywhere."""

    @property
    def enabled(self) -> bool:
        return False

    def decode(self, vin: str) -> VinSuggestion | None:
        return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


class HttpVinDecoder:
    """Optional adapter for a JSON provider that accepts ``{"vin": ...}`` via POST."""

    def __init__(self, url: str, api_key: str, timeout: float) -> None:
        self._url = url
        self._api_key = api_key
        self._timeout = timeout
        self._opener = urllib.request.build_opener(_NoRedirect())

    @property
    def enabled(self) -> bool:
        return True

    def decode(self, vin: str) -> VinSuggestion | None:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        request = urllib.request.Request(  # noqa: S310 - scheme is validated in build_vin_decoder
            self._url, data=json.dumps({"vin": vin}).encode(), headers=headers, method="POST"
        )
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                payload = json.loads(response.read(_MAX_RESPONSE_BYTES))
        except (OSError, ValueError) as exc:
            logger.warning("vin_decoder_failed", extra={"error_type": type(exc).__name__})
            raise VinDecoderError from None
        if not isinstance(payload, dict):
            raise VinDecoderError
        fields = {name: payload[name] for name in VinSuggestion.model_fields if name in payload}
        try:
            suggestion = VinSuggestion.model_validate(fields)
        except ValidationError:
            logger.warning("vin_decoder_invalid_response")
            raise VinDecoderError from None
        return suggestion if suggestion.model_dump(exclude_none=True) else None


def build_vin_decoder(settings: Settings) -> VinDecoder:
    if settings.vin_decoder_provider == "none":
        return NullVinDecoder()
    parts = urlsplit(settings.vin_decoder_url)
    allowed = {"https", "http"} if settings.environment in {"development", "test"} else {"https"}
    if parts.scheme not in allowed or not parts.netloc:
        raise ValueError("VIN_DECODER_URL must be a valid HTTPS URL")
    return HttpVinDecoder(
        settings.vin_decoder_url,
        settings.vin_decoder_api_key.get_secret_value(),
        settings.vin_decoder_timeout_seconds,
    )
