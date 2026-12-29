import uuid
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select

from app.models import RoleName, VariantVerificationRequest, Vehicle, VehicleVariant
from tests.helpers import audit_entries, create_user, db_session
from tests.vehicle_helpers import API, count, first_variant, fixture_rows, seed

QUEUE = f"{API}/admin/variant-requests"


@pytest.fixture
def users(auth_app: FastAPI) -> tuple[TestClient, TestClient]:
    seed(auth_app)
    owner, _ = create_user(auth_app, "sahip@example.com")
    admin, _ = create_user(auth_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    return owner, admin


def _unknown(owner: TestClient, **extra: Any) -> dict[str, Any]:
    make, model, _ = first_variant(owner)
    body = {
        "make_id": make,
        "model_id": model,
        "model_year": 2020,
        "verification_reason": "unsure",
        "verification_details": "Motor kodundan emin değilim.",
        **extra,
    }
    response = owner.post(f"{API}/vehicles", json=body)
    assert response.status_code == 201, response.text
    vehicle: dict[str, Any] = response.json()
    return vehicle


def test_unknown_variant_enters_verification_queue(
    users: tuple[TestClient, TestClient], engine: Engine
) -> None:
    owner, admin = users
    vehicle = _unknown(owner, vin="SNTETKTEST0001234")

    assert vehicle["variant_id"] is None
    assert vehicle["variant"] is None
    assert vehicle["variant_status"] == "pending"
    assert vehicle["verification"]["status"] == "pending"

    with db_session(engine) as db:
        stored = db.get(Vehicle, uuid.UUID(vehicle["id"]))
        assert stored is not None
        assert (stored.variant_id, stored.variant_status) == (None, "pending")
        request = db.scalars(select(VariantVerificationRequest)).one()
        assert request.vehicle_id == stored.id

    response = admin.get(QUEUE, params={"status": "pending"})
    [item] = response.json()["items"]
    assert item["vehicle_id"] == vehicle["id"]
    assert item["reason"] == "unsure"
    assert item["selection"]["make_name"] == "Sentetik Marka A"
    assert item["selection"]["model_year"] == 2020
    assert "SNTETKTEST0001234" not in response.text
    assert "••••" not in response.text


def test_vin_typed_into_details_is_scrubbed(users: tuple[TestClient, TestClient]) -> None:
    owner, admin = users
    _unknown(owner, verification_details="Şasi SNTETKTEST0001234")
    assert "SNTETKTEST0001234" not in admin.get(QUEUE).text


def test_admin_approves_with_existing_variant(
    users: tuple[TestClient, TestClient], engine: Engine
) -> None:
    owner, admin = users
    vehicle = _unknown(owner)
    _, _, variant = first_variant(admin)
    url = f"{QUEUE}/{vehicle['verification']['id']}"

    response = admin.patch(url, json={"action": "approve", "variant_id": variant["id"]})
    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["reviewed_by_user_id"] is not None

    current = owner.get(f"{API}/vehicles/{vehicle['id']}").json()
    assert current["variant_status"] == "verified"
    assert current["variant_id"] == variant["id"]
    assert current["verification"] is None
    assert len(audit_entries(engine, "variant_request.reviewed")) == 1

    again = admin.patch(url, json={"action": "reject", "review_note": "Geç kaldı"})
    assert again.status_code == 409


def test_admin_rejects_request(users: tuple[TestClient, TestClient]) -> None:
    owner, admin = users
    vehicle = _unknown(owner)
    url = f"{QUEUE}/{vehicle['verification']['id']}"
    assert admin.patch(url, json={"action": "reject"}).status_code == 422

    response = admin.patch(url, json={"action": "reject", "review_note": "Bilgi yetersiz."})
    assert response.json()["status"] == "rejected"
    current = owner.get(f"{API}/vehicles/{vehicle['id']}").json()
    assert current["variant_status"] == "rejected"
    assert current["variant_id"] is None
    assert current["verification"]["review_note"] == "Bilgi yetersiz."


def test_admin_creates_new_variant_from_request(
    users: tuple[TestClient, TestClient], engine: Engine
) -> None:
    owner, admin = users
    vehicle = _unknown(owner)
    url = f"{QUEUE}/{vehicle['verification']['id']}"
    before = count(engine, VehicleVariant)

    duplicate = admin.patch(
        url, json={"action": "create_variant", "new_variant": fixture_rows()[0]}
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "duplicate_variant"

    entry = {**fixture_rows()[0], "engine_code": "SNT-777"}
    response = admin.patch(url, json={"action": "create_variant", "new_variant": entry})
    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert count(engine, VehicleVariant) == before + 1

    current = owner.get(f"{API}/vehicles/{vehicle['id']}").json()
    assert current["variant_status"] == "verified"
    assert current["variant"]["engine_code"] == "SNT-777"


def test_owner_can_replace_pending_request(
    users: tuple[TestClient, TestClient], engine: Engine
) -> None:
    owner, admin = users
    vehicle = _unknown(owner)
    _, _, variant = first_variant(owner)
    response = owner.patch(f"{API}/vehicles/{vehicle['id']}", json={"variant_id": variant["id"]})
    assert response.json()["variant_status"] == "verified"
    assert admin.get(QUEUE, params={"status": "pending"}).json()["total"] == 0
    assert admin.get(QUEUE, params={"status": "cancelled"}).json()["total"] == 1

    reopened = owner.patch(
        f"{API}/vehicles/{vehicle['id']}", json={"verification_reason": "not_listed"}
    ).json()
    assert reopened["variant_status"] == "pending" and reopened["variant_id"] is None
    assert reopened["verification"]["reason"] == "not_listed"

    assert owner.delete(f"{API}/vehicles/{vehicle['id']}").status_code == 204
    assert count(engine, VariantVerificationRequest) == 0


def test_queue_requires_platform_admin(users: tuple[TestClient, TestClient]) -> None:
    owner, admin = users
    vehicle = _unknown(owner)
    url = f"{QUEUE}/{vehicle['verification']['id']}"
    body = {"action": "reject", "review_note": "x"}
    assert owner.get(QUEUE).status_code == 403
    assert owner.patch(url, json=body).status_code == 403
    assert admin.patch(f"{QUEUE}/{uuid.uuid4()}", json=body).status_code == 404
