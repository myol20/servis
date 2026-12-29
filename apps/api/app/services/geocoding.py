"""Address-to-coordinate adapter (ADR-005). No real provider has been chosen yet (OD-21)."""

import json
import logging
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from app.core.config import Settings
from app.models.geo import GeoPoint

logger = logging.getLogger(__name__)

SYNTHETIC_SERVICES = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_services.json"


def synthetic_services() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(SYNTHETIC_SERVICES.read_text(encoding="utf-8"))
    return data


def region_key(value: str) -> str:
    """Case-insensitive comparison form that handles the Turkish dotted and dotless i."""
    folded = unicodedata.normalize("NFKC", value).replace("İ", "i").replace("I", "ı")
    return " ".join(folded.casefold().split())


@dataclass(frozen=True)
class GeocodeQuery:
    address: str
    city: str
    district: str


class Geocoder(Protocol):
    def geocode(self, query: GeocodeQuery) -> GeoPoint | None: ...


def _key(query: GeocodeQuery) -> tuple[str, str, str]:
    return region_key(query.city), region_key(query.district), region_key(query.address)


class FixtureGeocoder:
    """Development/test adapter that only knows the synthetic fixture addresses."""

    def __init__(self, entries: dict[GeocodeQuery, GeoPoint] | None = None) -> None:
        if entries is None:
            entries = {
                GeocodeQuery(b["address"], b["city"], b["district"]): GeoPoint(b["lat"], b["lon"])
                for company in synthetic_services()["companies"]
                for b in company["branches"]
            }
        self._entries = {_key(query): point for query, point in entries.items()}

    def geocode(self, query: GeocodeQuery) -> GeoPoint | None:
        return self._entries.get(_key(query))


class NullGeocoder:
    """Used until a geocoding provider is configured."""

    def geocode(self, query: GeocodeQuery) -> GeoPoint | None:
        return None


def build_geocoder(settings: Settings) -> Geocoder:
    provider = settings.geocoder_provider
    if provider == "fixture" or (provider == "auto" and settings.is_development):
        return FixtureGeocoder()
    return NullGeocoder()


def safe_geocode(geocoder: Geocoder, query: GeocodeQuery) -> GeoPoint | None:
    try:
        return geocoder.geocode(query)
    except Exception as exc:
        logger.error("geocoding_failed", extra={"error_type": type(exc).__name__})
        return None
