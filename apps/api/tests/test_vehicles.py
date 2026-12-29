import json
import logging
import threading
import uuid
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, select

from app.core.config import Settings
from app.core.encryption import DecryptionError, FieldCipher, build_field_cipher, mask_identifier
from app.main import create_app
from app.models import AuditLog, MaintenanceRecord, RoleName, Vehicle, VehicleMileageEntry
from app.schemas.vehicle import VinSuggestion
from app.services.vin_decoder import (
    HttpVinDecoder,
    NullVinDecoder,
    VinDecoderError,
    build_vin_decoder,
)
from tests.helpers import audit_entries, create_user, db_session, error_of, new_client
from tests.vehicle_helpers import API, count, create_vehicle, first_variant, make_id, model_id, seed

VIN = "SNTETKTEST0001234"
PLATE = "00ZZ1234"


@pytest.fixture
def catalog_app(auth_app: FastAPI) -> FastAPI:
    seed(auth_app)
    return auth_app


@pytest.fixture
def owner(catalog_app: FastAPI) -> TestClient:
    client, _ = create_user(catalog_app, "sahip@example.com")
    return client


class _RawLogHandler(logging.Handler):
    """Captures records before any redaction is applied."""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(f"{record.getMessage()} {record.__dict__!r}")
        if record.exc_info:
            self.lines.append(logging.Formatter().formatException(record.exc_info))


@pytest.fixture
def raw_logs(catalog_app: FastAPI) -> Iterator[_RawLogHandler]:
    handler = _RawLogHandler()
    root = logging.getLogger()
    previous = root.level
    root.setLevel(logging.DEBUG)
    root.addHandler(handler)
    try:
        yield handler
    finally:
        root.removeHandler(handler)
        root.setLevel(previous)


def test_vehicle_crud_lifecycle(owner: TestClient, engine: Engine) -> None:
    vehicle = create_vehicle(owner, nickname="Sentetik araç", mileage_km=1000)
    assert vehicle["variant_status"] == "verified"
    assert vehicle["variant"]["make_name"] == "Sentetik Marka A"
    assert vehicle["vin_masked"] is None and vehicle["plate_masked"] is None

    url = f"{API}/vehicles/{vehicle['id']}"
    assert owner.get(f"{API}/vehicles").json()["total"] == 1
    assert owner.get(url).json()["nickname"] == "Sentetik araç"
    updated = owner.patch(url, json={"nickname": "Yeni ad"})
    assert updated.status_code == 200 and updated.json()["nickname"] == "Yeni ad"
    assert owner.delete(url).status_code == 204
    assert owner.get(url).status_code == 404
    assert count(engine, VehicleMileageEntry) == 0
    for action in ("vehicle.created", "vehicle.updated", "vehicle.deleted"):
        assert len(audit_entries(engine, action)) == 1


def test_model_of_another_make_is_rejected(owner: TestClient, engine: Engine) -> None:
    make_a, _, variant_a = first_variant(owner)
    make_b = make_id(owner, "Sentetik Marka B")
    model_b = model_id(owner, make_b)

    payloads: list[dict[str, Any]] = [
        {"make_id": make_a, "model_id": model_b, "variant_id": variant_a["id"]},
        {"make_id": make_a, "model_id": model_b, "verification_reason": "unknown"},
        {"make_id": make_b, "variant_id": variant_a["id"]},
    ]
    for payload in payloads:
        response = owner.post(f"{API}/vehicles", json=payload)
        assert response.status_code == 422
        assert response.json()["code"] == "model_make_mismatch"
    assert count(engine, Vehicle) == 0


def test_variant_must_match_selected_fields(owner: TestClient) -> None:
    make, model, variant = first_variant(owner)
    other_model = model_id(owner, make, "Model 2")
    mismatch = owner.post(
        f"{API}/vehicles", json={"model_id": other_model, "variant_id": variant["id"]}
    )
    assert mismatch.status_code == 422
    wrong_year = owner.post(
        f"{API}/vehicles",
        json={"model_id": model, "model_year": 2021, "variant_id": variant["id"]},
    )
    assert wrong_year.json()["code"] == "variant_selection_mismatch"
    assert owner.post(f"{API}/vehicles", json={"model_id": model}).status_code == 422


def test_other_users_vehicle_is_not_found(catalog_app: FastAPI, owner: TestClient) -> None:
    vehicle = create_vehicle(owner, nickname="Benim", mileage_km=500)
    stranger, _ = create_user(catalog_app, "yabanci@example.com")
    admin, _ = create_user(catalog_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    url = f"{API}/vehicles/{vehicle['id']}"
    missing = f"{API}/vehicles/{uuid.uuid4()}"
    record = {"performed_on": "2026-01-01", "maintenance_type": "periodic"}

    calls: list[tuple[str, str, Any]] = [
        ("GET", "", None),
        ("PATCH", "", {"nickname": "Ele geçirildi"}),
        ("PATCH", "", {"mileage_km": 1}),
        ("DELETE", "", None),
        ("GET", "/mileage-history", None),
        ("GET", "/maintenance-records", None),
        ("POST", "/maintenance-records", record),
    ]
    for client in (stranger, admin):
        for method, suffix, body in calls:
            foreign = client.request(method, url + suffix, json=body)
            absent = client.request(method, missing + suffix, json=body)
            assert foreign.status_code == 404, (method, suffix)
            assert error_of(foreign) == error_of(absent)
        assert client.get(f"{API}/vehicles").json()["items"] == []

    current = owner.get(url).json()
    assert (current["nickname"], current["mileage_km"]) == ("Benim", 500)
    assert new_client(catalog_app).get(url).status_code == 401


def test_mileage_decrease_requires_confirmation(owner: TestClient) -> None:
    vehicle = create_vehicle(owner, mileage_km=50_000)
    url = f"{API}/vehicles/{vehicle['id']}"

    assert owner.patch(url, json={"mileage_km": 51_000}).status_code == 200

    refused = owner.patch(url, json={"mileage_km": 40_000, "nickname": "Değişmemeli"})
    assert refused.status_code == 409
    assert refused.json()["code"] == "mileage_decrease_confirmation_required"
    current = owner.get(url).json()
    assert current["mileage_km"] == 51_000 and current["nickname"] is None

    confirmed = owner.patch(url, json={"mileage_km": 40_000, "confirm_mileage_decrease": True})
    assert confirmed.status_code == 200
    assert confirmed.json()["mileage_km"] == 40_000

    history = owner.get(f"{url}/mileage-history").json()["items"]
    assert [
        (h["previous_mileage_km"], h["mileage_km"], h["decrease_confirmed"]) for h in history
    ] == [
        (51_000, 40_000, True),
        (50_000, 51_000, False),
        (None, 50_000, False),
    ]
    assert owner.patch(url, json={"mileage_km": None}).status_code == 422


def test_maintenance_records(catalog_app: FastAPI, owner: TestClient, engine: Engine) -> None:
    vehicle = create_vehicle(owner)
    url = f"{API}/vehicles/{vehicle['id']}/maintenance-records"
    body = {
        "performed_on": "2026-03-01",
        "mileage_km": 12_000,
        "maintenance_type": "oil_change",
        "notes": "Sentetik bakım notu",
    }
    created = owner.post(url, json=body)
    assert created.status_code == 201
    record = created.json()
    assert {key: record[key] for key in body} == body
    assert owner.get(url).json()["total"] == 1
    assert owner.post(url, json={**body, "performed_on": "2999-01-01"}).status_code == 422

    other = create_vehicle(owner)
    wrong_parent = f"{API}/vehicles/{other['id']}/maintenance-records/{record['id']}"
    assert owner.delete(wrong_parent).status_code == 404

    assert owner.delete(f"{url}/{record['id']}").status_code == 204
    assert count(engine, MaintenanceRecord) == 0


def test_vin_is_encrypted_masked_and_never_logged(
    catalog_app: FastAPI, owner: TestClient, engine: Engine, raw_logs: _RawLogHandler
) -> None:
    vehicle = create_vehicle(owner, vin=VIN.lower(), plate="00 ZZ 1234")
    vehicle_id = uuid.UUID(vehicle["id"])
    url = f"{API}/vehicles/{vehicle_id}"

    with db_session(engine) as db:
        stored = db.get(Vehicle, vehicle_id)
        assert stored is not None
        assert stored.vin_encrypted is not None and stored.plate_encrypted is not None
        assert VIN.encode() not in stored.vin_encrypted
        assert PLATE.encode() not in stored.plate_encrypted
        cipher: FieldCipher = catalog_app.state.field_cipher
        assert cipher.decrypt(stored.vin_encrypted, f"vehicle:{vehicle_id}:vin") == VIN
        with pytest.raises(DecryptionError):
            cipher.decrypt(stored.vin_encrypted, f"vehicle:{vehicle_id}:plate")

    responses = [
        owner.get(url),
        owner.get(f"{API}/vehicles"),
        owner.patch(url, json={"vin": VIN, "nickname": "Güncel"}),
        owner.post(f"{API}/vehicles/vin-decode", json={"vin": VIN}),
        owner.post(f"{API}/vehicles", json={"verification_reason": "unknown", "vin": VIN + "X"}),
        owner.post(f"{API}/vehicles", json={"vin": VIN}),
    ]
    assert vehicle["vin_masked"] == "••••1234"
    assert vehicle["plate_masked"] == "••••1234"
    assert responses[0].json()["vin_masked"] == "••••1234"
    assert responses[4].status_code == 422
    for response in responses:
        assert VIN not in response.text.upper()
        assert PLATE not in response.text.upper()

    output = "\n".join(raw_logs.lines)
    assert "http_request" in output
    with db_session(engine) as db:
        audit = json.dumps([e.metadata_json for e in db.scalars(select(AuditLog))])
    for secret in (VIN, VIN.lower(), PLATE, "00 ZZ 1234", "••••1234"):
        assert secret not in output
        assert secret not in audit

    cleared = owner.patch(url, json={"vin": None}).json()
    assert cleared["vin_masked"] is None and cleared["plate_masked"] == "••••1234"


def test_identifiers_are_refused_without_encryption_key(
    settings: Settings, migrated_engine: Engine
) -> None:
    engine = migrated_engine
    unkeyed = settings.model_copy(update={"vehicle_data_encryption_key": SecretStr("")})
    app = create_app(unkeyed, engine)
    client, _ = create_user(app, "a@example.com")
    refused = client.post(f"{API}/vehicles", json={"verification_reason": "unknown", "vin": VIN})
    assert refused.status_code == 503
    assert refused.json()["code"] == "encryption_unavailable"
    assert count(engine, Vehicle) == 0
    assert (
        client.post(f"{API}/vehicles", json={"verification_reason": "unknown"}).status_code == 201
    )


def test_encryption_key_validation() -> None:
    with pytest.raises(ValueError, match="required"):
        build_field_cipher(Settings(_env_file=None, environment="production"))
    with pytest.raises(ValueError, match="32 bytes"):
        build_field_cipher(
            Settings(_env_file=None, vehicle_data_encryption_key=SecretStr("c2hvcnQ="))
        )
    assert mask_identifier("1234") == "••••"


def test_vin_decoder_is_disabled_by_default(catalog_app: FastAPI, owner: TestClient) -> None:
    assert isinstance(catalog_app.state.vin_decoder, NullVinDecoder)
    assert owner.get(f"{API}/vehicles/vin-decode").json() == {"enabled": False}
    response = owner.post(f"{API}/vehicles/vin-decode", json={"vin": VIN})
    assert response.json() == {"enabled": False, "suggestion": None, "candidates": []}


class _FakeDecoder:
    enabled = True

    def __init__(self, result: VinSuggestion | Exception) -> None:
        self.result = result

    def decode(self, vin: str) -> VinSuggestion | None:
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_vin_decoder_only_suggests(catalog_app: FastAPI, owner: TestClient, engine: Engine) -> None:
    suggestion = VinSuggestion(
        make="Sentetik Marka A", model="Model 1", model_year=2021, transmission="automatic"
    )
    catalog_app.state.vin_decoder = _FakeDecoder(suggestion)
    body = owner.post(f"{API}/vehicles/vin-decode", json={"vin": VIN}).json()
    assert body["enabled"] is True
    assert body["suggestion"]["make"] == "Sentetik Marka A"
    assert [c["transmission"] for c in body["candidates"]] == ["automatic"]
    assert count(engine, Vehicle) == 0

    catalog_app.state.vin_decoder = _FakeDecoder(VinDecoderError())
    failed = owner.post(f"{API}/vehicles/vin-decode", json={"vin": VIN})
    assert failed.status_code == 503
    assert VIN not in failed.text


def test_http_vin_decoder_is_enabled_by_configuration(settings: Settings) -> None:
    received: list[dict[str, Any]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers["Content-Length"])
            received.append(json.loads(self.rfile.read(length)))
            payload = json.dumps({"make": "Sentetik Marka A", "model_year": 2020}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args: Any) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/decode"
        decoder = build_vin_decoder(
            settings.model_copy(
                update={
                    "vin_decoder_provider": "http",
                    "vin_decoder_url": url,
                    "outbound_allow_private_hosts": True,
                }
            )
        )
        assert isinstance(decoder, HttpVinDecoder)
        result = decoder.decode(VIN)
    finally:
        server.shutdown()
        server.server_close()
    assert received == [{"vin": VIN}]
    assert result is not None and result.make == "Sentetik Marka A"

    with pytest.raises(ValueError, match="VIN_DECODER_URL"):
        build_vin_decoder(settings.model_copy(update={"vin_decoder_provider": "http"}))
