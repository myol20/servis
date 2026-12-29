import io
import json
import logging
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.logging import JsonFormatter
from app.core.redaction import MASK, redact, redact_text

# Synthetic values only.
VIN = "TESTV1N0000000001"
PLATE = "99 TST 999"
PHONE = "+90 500 000 00 00"
COORDS = "0.12345, 0.67890"


@pytest.fixture
def log_stream() -> Iterator[tuple[logging.Logger, io.StringIO]]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("tests.redaction")
    logger.handlers = [handler]
    logger.propagate = False
    logger.setLevel(logging.INFO)
    yield logger, stream
    logger.handlers = []


def test_redact_masks_sensitive_keys() -> None:
    data = {
        "vin": VIN,
        "plate": "x",
        "plaka": "x",
        "phoneNumber": "x",
        "telefon": "x",
        "lat": 1.5,
        "lon": 2.5,
        "coordinates": [1.5, 2.5],
        "nested": [{"vehicle_vin": "x", "make": "SENTETIK"}],
        "status": "ok",
    }
    result = redact(data)
    for key in ("vin", "plate", "plaka", "phoneNumber", "telefon", "lat", "lon", "coordinates"):
        assert result[key] == MASK
    assert result["nested"] == [{"vehicle_vin": MASK, "make": "SENTETIK"}]
    assert result["status"] == "ok"
    assert data["vin"] == VIN


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        (f"vehicle {VIN} loaded", VIN),
        (f"vehicle {VIN.lower()} loaded", VIN.lower()),
        ("car 34 ABC 123 seen", "34 ABC 123"),
        ("car 06AB1234 seen", "06AB1234"),
        (f"call {PHONE} now", PHONE),
        ("call 05000000000 now", "05000000000"),
        ("call (500) 000-00-00 now", "(500) 000-00-00"),
        (f"near {COORDS}", COORDS),
        ("geom POINT(0.5 0.25)", "0.5 0.25"),
        ("/services/nearby?lat=0.12&lon=0.34", "0.12"),
        ("plaka=34 abc 123", "abc 123"),
        ("phone: 0500 000 00 00", "000 00 00"),
    ],
)
def test_redact_text_masks_patterns(text: str, secret: str) -> None:
    result = redact_text(text)
    assert secret not in result
    assert MASK in result


@pytest.mark.parametrize(
    "text",
    [
        "GET /api/v1/health 200",
        "version 0.1.0",
        "2026-12-29T10:00:00+00:00",
        "request 3f2b8c1d9e7a4b6c8d0e1f2a3b4c5d6e",
        "duration_ms=12.5",
    ],
)
def test_redact_text_keeps_ordinary_values(text: str) -> None:
    assert redact_text(text) == text


def test_json_log_redacts_message_and_extras(
    log_stream: tuple[logging.Logger, io.StringIO],
) -> None:
    logger, stream = log_stream
    logger.info(
        "lookup for %s at %s",
        VIN,
        COORDS,
        extra={"phone": PHONE, "plate": PLATE, "payload": {"latitude": 0.5, "kind": "demo"}},
    )
    raw = stream.getvalue()
    entry = json.loads(raw)

    for secret in (VIN, COORDS, PHONE, PLATE):
        assert secret not in raw
    assert entry["level"] == "INFO"
    assert entry["phone"] == MASK
    assert entry["plate"] == MASK
    assert entry["payload"] == {"latitude": MASK, "kind": "demo"}


def test_json_log_redacts_exceptions(log_stream: tuple[logging.Logger, io.StringIO]) -> None:
    logger, stream = log_stream
    try:
        raise ValueError(f"invalid vin {VIN}")
    except ValueError:
        logger.exception("failed")
    raw = stream.getvalue()
    assert VIN not in raw
    assert MASK in json.loads(raw)["exception"]


def test_access_log_is_json_and_omits_query(client: TestClient) -> None:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.addHandler(handler)
    try:
        response = client.get("/api/v1/health", params={"lat": "0.12345", "vin": VIN})
    finally:
        root.removeHandler(handler)

    entries = [json.loads(line) for line in stream.getvalue().splitlines()]
    access = next(e for e in entries if e["message"] == "http_request")
    assert access["request_id"] == response.headers["X-Request-ID"]
    assert access["path"] == "/api/v1/health"
    assert access["status_code"] == 200
    assert VIN not in stream.getvalue()
    assert "0.12345" not in stream.getvalue()
