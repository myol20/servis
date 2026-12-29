import io
import json
import logging
import re
import struct
import uuid
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select

from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.fixtures.seed_services import seed_synthetic_services
from app.models import (
    Appointment,
    AuditLog,
    Base,
    Consent,
    PhoneVerification,
    RoleName,
    ServiceBranch,
    ServiceCompany,
    User,
)
from app.models.base import utcnow
from app.models.geo import Geography, GeoPoint, GeoPointType
from app.services.appointments import SHARE_POLICY_VERSION
from app.services.geocoding import (
    FixtureGeocoder,
    GeocodeQuery,
    NullGeocoder,
    build_geocoder,
    synthetic_services,
)
from app.services.service_search import LOCATION_POLICY_VERSION
from app.services.sms import InMemorySmsSender, UnconfiguredSmsSender, build_sms_sender
from tests.case_helpers import PNG, create_case
from tests.helpers import audit_entries, create_user, db_session, error_of, new_client
from tests.vehicle_helpers import API, count, create_vehicle, seed

SERVICES = f"{API}/services"
MANAGE = f"{API}/service-management"
APPOINTMENTS = f"{API}/appointments"
ORIGIN = {"lat": 39.0, "lon": 35.0}
PDF = b"%PDF-1.4\n" + b"0" * 32


@pytest.fixture
def network(auth_app: FastAPI) -> FastAPI:
    with db_session(auth_app.state.engine) as db:
        assert seed_synthetic_services(db, auth_app.state.settings) == 8
    return auth_app


@pytest.fixture
def owner(network: FastAPI) -> TestClient:
    client, _ = create_user(network, "sahip@example.com")
    return client


def allow_location(client: TestClient) -> None:
    response = client.post(
        f"{SERVICES}/location-consent",
        json={"granted": True, "policy_version": LOCATION_POLICY_VERSION},
    )
    assert response.status_code == 200, response.text
    assert response.json()["granted"] is True


def nearby(client: TestClient, **params: Any) -> Any:
    return client.get(f"{SERVICES}/nearby", params={**ORIGIN, "radius_km": 10, **params})


def names(items: list[dict[str, Any]]) -> list[str]:
    return [item["name"].removeprefix("SENTETİK Şube ") for item in items]


def branch_id(engine: Engine, short: str) -> uuid.UUID:
    with db_session(engine) as db:
        return db.scalars(
            select(ServiceBranch.id).where(ServiceBranch.name == f"SENTETİK Şube {short}")
        ).one()


def assign_manager(engine: Engine, company: str, user_id: uuid.UUID) -> None:
    with db_session(engine) as db:
        row = db.scalars(
            select(ServiceCompany).where(
                ServiceCompany.legal_name == f"SENTETİK Servis Şirketi {company}"
            )
        ).one()
        row.manager_user_id = user_id
        db.commit()


def next_weekday(hour: int = 10, days: int = 1) -> str:
    tz = timezone(timedelta(hours=3))
    day = utcnow().astimezone(tz) + timedelta(days=days)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return datetime(day.year, day.month, day.day, hour, tzinfo=tz).isoformat()


# Search and ranking


def test_nearby_orders_by_distance(owner: TestClient) -> None:
    allow_location(owner)
    response = nearby(owner)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["mode"] == "nearby"
    assert names(body["organic"]) == ["A1", "B2", "B1", "A2"]
    distances = [item["distance_km"] for item in body["organic"]]
    assert distances == sorted(distances)
    assert distances[0] == pytest.approx(1.0, abs=0.05)
    assert distances[-1] == pytest.approx(5.0, abs=0.1)
    assert response.headers["Cache-Control"] == "private, no-store"

    assert names(nearby(owner, radius_km=2.5).json()["organic"]) == ["A1", "B2"]
    page = nearby(owner, limit=2, offset=1).json()
    assert names(page["organic"]) == ["B2", "B1"]
    assert page["total"] == 4


def test_unverified_and_inactive_branches_are_hidden(owner: TestClient, engine: Engine) -> None:
    allow_location(owner)
    listed = set(names(nearby(owner, radius_km=100).json()["organic"]))
    region = owner.get(f"{SERVICES}/search", params={"city": "SENTETİK İl 1"}).json()
    for hidden in ("A3", "A4", "C1"):
        assert hidden not in listed
        assert hidden not in names(region["organic"])
        assert owner.get(f"{SERVICES}/{branch_id(engine, hidden)}").status_code == 404

    with db_session(engine) as db:
        company = db.scalars(
            select(ServiceCompany).where(ServiceCompany.legal_name == "SENTETİK Servis Şirketi A")
        ).one()
        company.verification_status = "suspended"
        db.commit()
    assert names(nearby(owner).json()["organic"]) == ["B2", "B1"]


def test_specialty_filter(owner: TestClient) -> None:
    allow_location(owner)
    assert names(nearby(owner, specialty="engine").json()["organic"]) == ["A1", "B1", "A2"]
    assert nearby(owner, specialty="suspension").json()["organic"] == []
    assert nearby(owner, specialty="unknown").status_code == 422


def test_sponsored_is_labeled_and_does_not_change_organic_order(
    network: FastAPI, owner: TestClient, engine: Engine
) -> None:
    allow_location(owner)
    before = nearby(owner).json()
    assert names(before["sponsored"]) == ["B1"]
    assert before["sponsored"][0]["label"] == "Sponsorlu"
    assert all("label" not in item for item in before["organic"])

    admin, _ = create_user(network, "admin@example.com", RoleName.PLATFORM_ADMIN)
    for short, value in (("B1", False), ("A2", True)):
        response = admin.patch(
            f"{API}/admin/service-branches/{branch_id(engine, short)}/sponsorship",
            json={"is_sponsored": value},
        )
        assert response.status_code == 200
    after = nearby(owner).json()
    assert names(after["sponsored"]) == ["A2"]
    assert after["organic"] == before["organic"]

    network.state.settings.sponsored_listings_enabled = False
    disabled = nearby(owner).json()
    assert disabled["sponsored"] == []
    assert disabled["organic"] == before["organic"]


def test_branch_detail_shows_availability(owner: TestClient, engine: Engine) -> None:
    body = owner.get(f"{SERVICES}/{branch_id(engine, 'A1')}").json()
    assert body["is_synthetic"] is True
    assert body["availability"]
    assert all(day["remaining"] == 5 for day in body["availability"])
    assert all(datetime.fromisoformat(day["date"]).weekday() != 6 for day in body["availability"])


# Location consent


def test_without_consent_region_search_works_and_no_coordinates_are_needed(
    owner: TestClient,
) -> None:
    catalog = owner.get(f"{SERVICES}/catalog").json()
    assert catalog["location_consent"]["granted"] is False
    assert catalog["regions"][0] == {
        "city": "SENTETİK İl 1",
        "districts": ["SENTETİK İlçe 1", "SENTETİK İlçe 2"],
    }

    for response in (nearby(owner), owner.get(f"{SERVICES}/nearby")):
        status, code, _ = error_of(response)
        assert (status, code) == (403, "location_consent_required")

    region = owner.get(
        f"{SERVICES}/search", params={"city": "sentetik il 1", "district": "SENTETİK İlçe 2"}
    )
    assert region.status_code == 200, region.text
    body = region.json()
    assert body["mode"] == "region"
    assert names(body["organic"]) == ["A2", "B2"]
    assert all(i["coordinates"] is None and i["distance_km"] is None for i in body["organic"])

    city_only = owner.get(f"{SERVICES}/search", params={"city": "SENTETİK İl 1"}).json()
    assert names(city_only["organic"]) == ["A1", "A2", "B1", "B2"]
    assert names(city_only["sponsored"]) == ["B1"]
    assert owner.get(f"{SERVICES}/search", params={"city": "Yok"}).json()["total"] == 0
    rejected = owner.get(f"{SERVICES}/search", params={"city": "SENTETİK İl 1", **ORIGIN})
    assert error_of(rejected)[:2] == (422, "coordinates_not_accepted")


def test_location_consent_is_explicit_and_revocable(owner: TestClient, engine: Engine) -> None:
    url = f"{SERVICES}/location-consent"
    for body in (
        {"granted": False, "policy_version": LOCATION_POLICY_VERSION},
        {"granted": "true", "policy_version": LOCATION_POLICY_VERSION},
        {"granted": True, "policy_version": "old"},
    ):
        assert owner.post(url, json=body).status_code in {403, 409, 422}
    assert count(engine, Consent) == 0

    allow_location(owner)
    allow_location(owner)
    assert count(engine, Consent) == 1
    assert owner.delete(url).status_code == 204
    assert nearby(owner).status_code == 403
    with db_session(engine) as db:
        assert db.scalars(select(Consent)).one().withdrawn_at is not None


@pytest.mark.parametrize(
    "params",
    [{"lat": 91}, {"lon": -181}, {"lat": "nan"}, {"lon": "abc"}, {"radius_km": 0}],
)
def test_invalid_nearby_parameters(owner: TestClient, params: dict[str, Any]) -> None:
    allow_location(owner)
    assert nearby(owner, **params).status_code == 422


class _RawCapture(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.records: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        # The test client's own request log is not produced by the server.
        if record.name.startswith(("httpx", "httpcore")):
            return
        self.records.append(f"{record.getMessage()} {record.__dict__!r}")


@pytest.fixture
def captured(network: FastAPI) -> Iterator[tuple[io.StringIO, _RawCapture]]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    raw = _RawCapture()
    root = logging.getLogger()
    previous = root.level
    root.setLevel(logging.DEBUG)
    root.addHandler(handler)
    root.addHandler(raw)
    try:
        yield stream, raw
    finally:
        root.removeHandler(handler)
        root.removeHandler(raw)
        root.setLevel(previous)


def test_coordinates_are_neither_logged_nor_stored(
    owner: TestClient, engine: Engine, captured: tuple[io.StringIO, _RawCapture]
) -> None:
    stream, raw = captured
    lat, lon = "39.004321", "35.001234"
    allow_location(owner)
    response = nearby(owner, lat=lat, lon=lon)
    assert response.status_code == 200
    assert nearby(owner, lat=lat, lon="999.123456").status_code == 422

    output = stream.getvalue()
    assert "service_search" in output
    unredacted = "\n".join(raw.records)
    with db_session(engine) as db:
        stored = json.dumps(
            [
                [str(value) for value in row]
                for table in Base.metadata.sorted_tables
                for row in db.execute(select(table))
            ]
        )
        audit = json.dumps([entry.metadata_json for entry in db.scalars(select(AuditLog))])
    for secret in (lat, lon, "999.123456"):
        assert secret not in output
        assert secret not in unredacted
        assert secret not in stored
        assert secret not in audit
        assert secret not in response.text


def test_search_requires_authentication(network: FastAPI) -> None:
    client = new_client(network)
    assert nearby(client).status_code == 401
    assert client.get(f"{SERVICES}/search", params={"city": "x"}).status_code == 401


# Appointments


@pytest.fixture
def booking(network: FastAPI, owner: TestClient, engine: Engine) -> dict[str, Any]:
    seed(network)
    vehicle = create_vehicle(owner, mileage_km=50000, plate="00ZZ1234")
    case = create_case(owner, vehicle["id"], description="Klima soğutmuyor")
    return {
        "case_id": case["id"],
        "branch_id": str(branch_id(engine, "A1")),
        "requested_at": next_weekday(),
        "share_fields": ["vehicle", "symptoms", "description"],
    }


def approved(client: TestClient, draft: dict[str, Any]) -> dict[str, Any]:
    response = client.post(f"{APPOINTMENTS}/preview", json=draft)
    assert response.status_code == 200, response.text
    preview = response.json()
    return {
        **draft,
        "consent_granted": True,
        "policy_version": preview["policy_version"],
        "preview_hash": preview["preview_hash"],
    }


def test_appointment_without_consent_transfers_nothing(
    network: FastAPI, owner: TestClient, engine: Engine, booking: dict[str, Any]
) -> None:
    manager, manager_id = create_user(network, "yonetici@example.com", RoleName.SERVICE_MANAGER)
    assign_manager(engine, "A", manager_id)
    inbox = f"{MANAGE}/branches/{booking['branch_id']}/appointments"

    preview = owner.post(f"{APPOINTMENTS}/preview", json=booking).json()
    fields = [item["field"] for item in preview["items"]]
    assert fields == ["name", "vehicle", "symptoms", "description"]
    assert "00ZZ1234" not in json.dumps(preview)

    for extra in ({}, {"consent_granted": False}, {"consent_granted": "true"}):
        body = {
            **booking,
            "policy_version": preview["policy_version"],
            "preview_hash": preview["preview_hash"],
            **extra,
        }
        assert owner.post(APPOINTMENTS, json=body).status_code in {403, 422}

    stale = {**approved(owner, booking), "share_fields": ["vehicle"]}
    assert error_of(owner.post(APPOINTMENTS, json=stale))[:2] == (409, "preview_outdated")
    assert count(engine, Appointment) == 0
    assert count(engine, Consent) == 0
    assert manager.get(inbox).json()["items"] == []

    created = owner.post(APPOINTMENTS, json=approved(owner, booking))
    assert created.status_code == 201, created.text
    assert created.json()["shared_items"] == preview["items"]
    with db_session(engine) as db:
        consent = db.scalars(select(Consent)).one()
        assert consent.purpose == "appointment_share"
        assert consent.policy_version == SHARE_POLICY_VERSION
    [entry] = audit_entries(engine, "appointment.requested")
    assert "Klima" not in json.dumps(entry.metadata_json, ensure_ascii=False)

    [received] = manager.get(inbox).json()["items"]
    assert received["shared_items"] == preview["items"]
    decided = manager.patch(f"{inbox}/{received['id']}", json={"decision": "confirm"})
    assert decided.json()["status"] == "confirmed"

    cancelled = owner.post(f"{APPOINTMENTS}/{received['id']}/cancel").json()
    assert cancelled["status"] == "cancelled"
    assert cancelled["consent_active"] is False
    assert manager.get(inbox).json()["items"] == []
    with db_session(engine) as db:
        assert db.scalars(select(Appointment)).one().shared_data_json == {"items": []}


def test_appointment_shares_only_selected_fields(
    owner: TestClient, engine: Engine, booking: dict[str, Any]
) -> None:
    missing = owner.post(f"{APPOINTMENTS}/preview", json={**booking, "share_fields": ["phone"]})
    assert error_of(missing)[:2] == (422, "phone_missing")
    with db_session(engine) as db:
        db.scalars(select(User)).one().phone = "0000 000 0099"
        db.commit()
    draft = {**booking, "share_fields": ["phone"]}
    created = owner.post(APPOINTMENTS, json=approved(owner, draft)).json()
    assert [item["field"] for item in created["shared_items"]] == ["name", "phone"]


def test_appointment_rules_and_isolation(
    network: FastAPI, owner: TestClient, engine: Engine, booking: dict[str, Any]
) -> None:
    stranger, _ = create_user(network, "yabanci@example.com")
    assert stranger.post(f"{APPOINTMENTS}/preview", json=booking).status_code == 404

    closed = {**booking, "requested_at": next_weekday(hour=22)}
    assert error_of(owner.post(f"{APPOINTMENTS}/preview", json=closed))[1] == "branch_closed"
    past = {**booking, "requested_at": (utcnow() - timedelta(hours=1)).isoformat()}
    assert owner.post(f"{APPOINTMENTS}/preview", json=past).status_code == 422
    hidden = {**booking, "branch_id": str(branch_id(engine, "A3"))}
    assert owner.post(f"{APPOINTMENTS}/preview", json=hidden).status_code == 404

    created = owner.post(APPOINTMENTS, json=approved(owner, booking)).json()
    url = f"{APPOINTMENTS}/{created['id']}"
    assert stranger.get(url).status_code == 404
    assert stranger.post(f"{url}/cancel").status_code == 404
    assert stranger.get(APPOINTMENTS).json()["total"] == 0
    assert error_of(owner.post(f"{APPOINTMENTS}/preview", json=booking))[1] == "appointment_exists"

    with db_session(engine) as db:
        branch = db.get(ServiceBranch, uuid.UUID(booking["branch_id"]))
        assert branch is not None
        branch.capacity_per_day = 1
        db.commit()
    other_case = create_case(owner, create_vehicle(owner)["id"])
    full = {**booking, "case_id": other_case["id"]}
    assert error_of(owner.post(f"{APPOINTMENTS}/preview", json=full))[1] == "capacity_full"


# Management


def test_manager_cannot_edit_another_companys_branch(network: FastAPI, engine: Engine) -> None:
    manager, manager_id = create_user(network, "y1@example.com", RoleName.SERVICE_MANAGER)
    _, other_id = create_user(network, "y2@example.com", RoleName.SERVICE_MANAGER)
    assign_manager(engine, "A", manager_id)
    assign_manager(engine, "B", other_id)
    own, foreign = branch_id(engine, "A1"), branch_id(engine, "B1")

    for target in (foreign, branch_id(engine, "C1"), uuid.uuid4()):
        url = f"{MANAGE}/branches/{target}"
        assert manager.patch(url, json={"name": "Değişti"}).status_code == 404
        assert manager.get(url).status_code == 404
        assert manager.get(f"{url}/appointments").status_code == 404
        assert manager.post(f"{url}/phone-verification").status_code == 404
    with db_session(engine) as db:
        branch = db.get(ServiceBranch, foreign)
        assert branch is not None and branch.name == "SENTETİK Şube B1"
        foreign_company = branch.company_id

    owner, _ = create_user(network, "sahip@example.com")
    assert owner.patch(f"{MANAGE}/branches/{own}", json={"name": "x"}).status_code == 403
    assert manager.patch(f"{MANAGE}/branches/{own}", json={"is_sponsored": True}).status_code == 422

    updated = manager.patch(
        f"{MANAGE}/branches/{own}",
        json={"capacity_per_day": 8, "specialties": ["engine", "climate"]},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["capacity_per_day"] == 8
    assert sorted(updated.json()["specialties"]) == ["climate", "engine"]
    assert updated.json()["active"] is True

    listed = manager.get(f"{MANAGE}/branches").json()
    assert listed["total"] == 4
    hijack = manager.post(
        f"{MANAGE}/applications",
        json={"company_id": str(foreign_company), "branch": branch_payload()},
    )
    assert hijack.status_code == 404

    moved = manager.patch(f"{MANAGE}/branches/{own}", json={"address": "SENTETİK Adres 99"}).json()
    assert moved["verification_status"] == "pending"
    assert moved["active"] is False
    assert moved["coordinates"] is None
    assert manager.patch(f"{MANAGE}/branches/{own}", json={"active": True}).status_code == 409


def branch_payload(**extra: Any) -> dict[str, Any]:
    return {
        "name": "SENTETİK Yeni Şube",
        "address": "SENTETİK Adres 1",
        "city": "SENTETİK İl 1",
        "district": "SENTETİK İlçe 1",
        "phone": "0000 000 0010",
        "hours": {"mon": {"open": "09:00", "close": "17:00"}},
        "capacity_per_day": 4,
        "specialties": ["engine"],
        **extra,
    }


def sms_code(app: FastAPI) -> str:
    sender = app.state.sms_sender
    assert isinstance(sender, InMemorySmsSender)
    match = re.search(r"\d{6}", sender.outbox[-1].body)
    assert match is not None
    return match.group(0)


def upload_document(client: TestClient, application_id: str, content: bytes = PDF) -> Any:
    return client.post(
        f"{MANAGE}/applications/{application_id}/documents",
        params={"document_type": "tax_certificate"},
        content=content,
        headers={"Content-Type": "application/pdf", "X-File-Extension": "pdf"},
    )


def test_application_review_flow(auth_app: FastAPI, engine: Engine) -> None:
    manager, _ = create_user(auth_app, "y1@example.com", RoleName.SERVICE_MANAGER)
    other, _ = create_user(auth_app, "y2@example.com", RoleName.SERVICE_MANAGER)
    admin, _ = create_user(auth_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    owner, _ = create_user(auth_app, "sahip@example.com")

    created = manager.post(
        f"{MANAGE}/applications",
        json={"legal_name": "SENTETİK Yeni Şirket", "branch": branch_payload()},
    )
    assert created.status_code == 201, created.text
    application = created.json()
    assert application["status"] == "submitted"
    assert application["branch"]["coordinates"] == {"lat": 39.009, "lon": 35.0}
    app_id, bid = application["id"], application["branch_id"]
    assert other.get(f"{MANAGE}/applications/{app_id}").status_code == 404
    assert owner.get(f"{SERVICES}/{bid}").status_code == 404

    review = f"{API}/admin/service-applications/{app_id}"
    assert manager.patch(review, json={"action": "approve"}).status_code == 403
    assert admin.patch(review, json={"action": "approve"}).status_code == 409
    assert admin.patch(review, json={"action": "start_review"}).json()["status"] == "in_review"
    assert error_of(admin.patch(review, json={"action": "approve"}))[1] == "document_required"

    assert upload_document(manager, app_id, PNG).status_code == 415
    assert upload_document(other, app_id).status_code == 404
    document = upload_document(manager, app_id)
    assert document.status_code == 201, document.text
    assert "storage_key" not in document.json()
    content = f"{MANAGE}/applications/{app_id}/documents/{document.json()['id']}/content"
    assert manager.get(content).content == PDF
    assert admin.get(content).content == PDF
    assert other.get(content).status_code == 404
    assert owner.get(content).status_code == 403

    assert error_of(admin.patch(review, json={"action": "approve"}))[1] == (
        "phone_verification_required"
    )
    phone = f"{MANAGE}/branches/{bid}/phone-verification"
    assert manager.post(phone).status_code == 201
    code = sms_code(auth_app)
    wrong = "000000" if code != "000000" else "111111"
    assert manager.post(f"{phone}/confirm", json={"code": wrong}).status_code == 422
    with db_session(engine) as db:
        row = db.scalars(select(PhoneVerification)).one()
        assert row.attempts == 1 and code not in row.code_hash
    assert manager.post(f"{phone}/confirm", json={"code": code}).json()["verified"] is True

    assert admin.patch(review, json={"action": "approve"}).json()["status"] == "approved"
    assert owner.get(f"{SERVICES}/{bid}").status_code == 200
    assert admin.patch(review, json={"action": "suspend"}).status_code == 422
    suspended = admin.patch(review, json={"action": "suspend", "review_note": "SENTETİK"})
    assert suspended.json()["status"] == "suspended"
    assert owner.get(f"{SERVICES}/{bid}").status_code == 404


def test_phone_verification_limits(auth_app: FastAPI) -> None:
    manager, _ = create_user(auth_app, "y1@example.com", RoleName.SERVICE_MANAGER)
    bid = manager.post(
        f"{MANAGE}/applications",
        json={"legal_name": "SENTETİK Yeni Şirket", "branch": branch_payload()},
    ).json()["branch_id"]
    phone = f"{MANAGE}/branches/{bid}/phone-verification"
    assert manager.post(phone).status_code == 201
    code = sms_code(auth_app)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert manager.post(f"{phone}/confirm", json={"code": wrong}).status_code == 422
    assert manager.post(f"{phone}/confirm", json={"code": code}).status_code == 409
    assert manager.post(phone).status_code == 201
    assert manager.post(phone).status_code == 201
    assert manager.post(phone).status_code == 429


def test_unconfigured_sms_provider_returns_503(auth_app: FastAPI, engine: Engine) -> None:
    auth_app.state.sms_sender = UnconfiguredSmsSender()
    manager, _ = create_user(auth_app, "y1@example.com", RoleName.SERVICE_MANAGER)
    bid = manager.post(
        f"{MANAGE}/applications",
        json={"legal_name": "SENTETİK Yeni Şirket", "branch": branch_payload()},
    ).json()["branch_id"]
    response = manager.post(f"{MANAGE}/branches/{bid}/phone-verification")
    assert error_of(response)[:2] == (503, "sms_unavailable")
    assert count(engine, PhoneVerification) == 0


# Adapters and fixtures


def test_fixture_adapters_are_development_only(settings: Settings) -> None:
    geocoder = build_geocoder(settings)
    assert isinstance(geocoder, FixtureGeocoder)
    point = geocoder.geocode(GeocodeQuery("SENTETİK Adres 1", "SENTETİK İl 1", "SENTETİK İlçe 1"))
    assert point == GeoPoint(39.009, 35.0)
    assert geocoder.geocode(GeocodeQuery("Bilinmeyen", "X", "Y")) is None

    production = Settings(_env_file=None, environment="production")
    assert isinstance(build_geocoder(production), NullGeocoder)
    assert isinstance(build_sms_sender(production), UnconfiguredSmsSender)
    assert production.sponsored_listings is False
    with pytest.raises(ValueError):
        Settings(_env_file=None, environment="production", geocoder_provider="fixture")


def test_service_fixture_is_explicitly_synthetic(network: FastAPI, engine: Engine) -> None:
    for company in synthetic_services()["companies"]:
        assert company["legal_name"].startswith("SENTETİK")
        for branch in company["branches"]:
            for key in ("name", "address", "city", "district"):
                assert branch[key].startswith("SENTETİK")
            assert branch["phone"].startswith("0000")
    with db_session(engine) as db:
        assert seed_synthetic_services(db, network.state.settings) == 0
        with pytest.raises(RuntimeError):
            seed_synthetic_services(db, Settings(_env_file=None, environment="production"))


def test_geography_reads_postgis_ewkb(engine: Engine) -> None:
    ewkb = struct.pack("<BIIdd", 1, 0x20000001, 4326, 35.25, 39.5).hex()
    assert GeoPointType().process_result_value(ewkb, engine.dialect) == GeoPoint(39.5, 35.25)
    # Reflection passes the column's type arguments as strings.
    assert Geography("Point", "4326").get_col_spec() == Geography().get_col_spec()
