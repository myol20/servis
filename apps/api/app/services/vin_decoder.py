import json
import logging
from typing import Protocol

from pydantic import ValidationError

from app.core.config import Settings
from app.core.ssrf import Destination, UnsafeUrlError, parse_destination, post_json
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


class HttpVinDecoder:
    """Optional adapter for a JSON provider that accepts ``{"vin": ...}`` via POST."""

    def __init__(
        self, destination: Destination, api_key: str, timeout: float, *, allow_private: bool
    ) -> None:
        self._destination = destination
        self._api_key = api_key
        self._timeout = timeout
        self._allow_private = allow_private

    @property
    def enabled(self) -> bool:
        return True

    def decode(self, vin: str) -> VinSuggestion | None:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        try:
            raw = post_json(
                self._destination,
                json.dumps({"vin": vin}).encode(),
                headers,
                timeout=self._timeout,
                max_bytes=_MAX_RESPONSE_BYTES,
                allow_private=self._allow_private,
            )
            payload = json.loads(raw)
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
    allow_private = settings.is_development and settings.outbound_allow_private_hosts
    try:
        destination = parse_destination(
            settings.vin_decoder_url,
            allow_http=settings.is_development,
            allow_private=allow_private,
        )
    except UnsafeUrlError:
        raise ValueError("VIN_DECODER_URL must be a valid public HTTPS URL") from None
    return HttpVinDecoder(
        destination,
        settings.vin_decoder_api_key.get_secret_value(),
        settings.vin_decoder_timeout_seconds,
        allow_private=allow_private,
    )
