import csv
import io
import json
import uuid
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.fixtures.seed import seed_synthetic_catalog
from app.models import AuditLog, RoleName, VehicleMake, VehicleModel, VehicleVariant
from app.models.vehicle import VARIANT_IDENTITY_FIELDS
from tests.helpers import audit_entries, create_user, db_session, new_client
from tests.vehicle_helpers import API, count, fixture_rows, make_id, model_id, seed, variants

IMPORT_URL = f"{API}/admin/vehicle-catalog/import"


@pytest.fixture
def admin(auth_app: FastAPI) -> TestClient:
    client, _ = create_user(auth_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    return client


def _import(client: TestClient, rows: list[Any], dry_run: bool = False) -> dict[str, Any]:
    response = client.post(
        IMPORT_URL, json={"format": "json", "content": json.dumps(rows), "dry_run": dry_run}
    )
    assert response.status_code == 200, response.text
    report: dict[str, Any] = response.json()
    return report


def _csv(rows: list[dict[str, Any]]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def _catalog_size(engine: Engine) -> tuple[int, int, int]:
    return count(engine, VehicleMake), count(engine, VehicleModel), count(engine, VehicleVariant)


def test_fixture_is_explicitly_synthetic() -> None:
    for row in fixture_rows():
        assert row["make"].startswith("Sentetik Marka")
        assert row["model"].startswith("Model ")
        assert row["engine_code"].startswith("SNT-")


def test_synthetic_seed_refuses_production(migrated_engine: Engine) -> None:
    settings = Settings(_env_file=None, environment="production")
    with db_session(migrated_engine) as db, pytest.raises(RuntimeError):
        seed_synthetic_catalog(db, settings)


def test_variants_differing_in_year_engine_or_transmission_stay_separate(
    admin: TestClient, engine: Engine
) -> None:
    base = fixture_rows()[0]
    rows = [
        base,
        {**base, "model_year": base["model_year"] + 1},
        {**base, "engine_code": "SNT-999"},
        {**base, "transmission": "automatic"},
        {**base, "body_type": "Sentetik Kasa Z"},
        {**base, "fuel_type": "diesel"},
        {**base, "engine_displacement": 1999},
    ]
    report = _import(admin, rows)
    assert report["created_rows"] == len(rows)
    assert report["errors"] == []

    model = model_id(admin, make_id(admin))
    listed = variants(admin, model)
    assert len({item["id"] for item in listed}) == len(rows)

    def identity(item: dict[str, Any]) -> tuple[Any, ...]:
        return tuple(item[field] for field in VARIANT_IDENTITY_FIELDS)

    assert {identity(item) for item in listed} == {identity(row) for row in rows}

    for item in listed:
        response = admin.post(f"{API}/vehicles", json={"model_id": model, "variant_id": item["id"]})
        assert response.status_code == 201
        assert identity(response.json()["variant"]) == identity(item)

    with db_session(engine) as db:
        stored = db.scalars(select(VehicleVariant)).first()
        assert stored is not None
        db.add(
            VehicleVariant(
                model_id=stored.model_id,
                **{field: getattr(stored, field) for field in VARIANT_IDENTITY_FIELDS},
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()


def test_catalog_endpoints_follow_hierarchy(auth_app: FastAPI) -> None:
    seed(auth_app)
    client, _ = create_user(auth_app, "a@example.com")
    make_a = make_id(client)
    make_b = make_id(client, "Sentetik Marka B")
    models_b = client.get(f"{API}/vehicle-catalog/models", params={"make_id": make_b}).json()
    assert [item["make_id"] for item in models_b["items"]] == [make_b]

    model = model_id(client, make_a)
    only_2021 = variants(client, model, 2021)
    assert len(only_2021) == 2
    assert {item["model_year"] for item in only_2021} == {2021}
    assert {item["model_id"] for item in only_2021} == {model}

    page = client.get(f"{API}/vehicle-catalog/makes", params={"limit": 1}).json()
    assert (len(page["items"]), page["total"]) == (1, 2)
    missing = client.get(f"{API}/vehicle-catalog/models", params={"make_id": str(uuid.uuid4())})
    assert missing.status_code == 404
    assert new_client(auth_app).get(f"{API}/vehicle-catalog/makes").status_code == 401


def test_import_dry_run_does_not_change_database(admin: TestClient, engine: Engine) -> None:
    rows = fixture_rows()
    audit_before = count(engine, AuditLog)
    report = _import(admin, [*rows, {**rows[0], "model_year": "yirmi"}], dry_run=True)

    assert report["dry_run"] is True
    assert report["valid_rows"] == len(rows)
    assert report["created_rows"] == 0
    assert report["failed_rows"] == 1
    [error] = report["errors"]
    assert (error["row"], error["field"], error["code"]) == (
        len(rows) + 1,
        "model_year",
        "invalid_value",
    )
    assert _catalog_size(engine) == (0, 0, 0)
    assert count(engine, AuditLog) == audit_before


def test_import_defaults_to_dry_run(admin: TestClient, engine: Engine) -> None:
    response = admin.post(
        IMPORT_URL, json={"format": "json", "content": json.dumps(fixture_rows())}
    )
    assert response.json()["dry_run"] is True
    assert _catalog_size(engine) == (0, 0, 0)


def test_invalid_and_duplicate_rows_fail_individually(admin: TestClient, engine: Engine) -> None:
    rows = fixture_rows()
    _import(admin, [rows[0]])

    payload: list[Any] = [
        rows[1],
        {**rows[2], "fuel_type": "buhar"},
        rows[0],
        {**rows[1], "make": "  sentetik   marka a ", "notes": "başka not"},
        "satır değil",
        {**rows[3], "engine_code": None, "engine_displacement": None},
        rows[4],
    ]
    report = _import(admin, payload)

    assert report["total_rows"] == len(payload)
    assert report["created_rows"] == 2
    assert report["failed_rows"] == 5
    assert [(e["row"], e["code"]) for e in report["errors"]] == [
        (2, "invalid_value"),
        (3, "duplicate_in_catalog"),
        (4, "duplicate_in_file"),
        (5, "invalid_row"),
        (6, "invalid_value"),
    ]
    assert _catalog_size(engine) == (1, 1, 3)
    created = [e.metadata_json["created_rows"] for e in audit_entries(engine, "catalog.imported")]
    assert sorted(created) == [1, 2]


def test_csv_import_reports_line_numbers(admin: TestClient, engine: Engine) -> None:
    rows = fixture_rows()[:3]
    content = _csv([rows[0], {**rows[1], "engine_displacement": "-5"}, rows[2]])
    response = admin.post(IMPORT_URL, json={"format": "csv", "content": content, "dry_run": False})
    report = response.json()
    assert report["created_rows"] == 2
    assert [(e["row"], e["field"]) for e in report["errors"]] == [(3, "engine_displacement")]
    assert count(engine, VehicleVariant) == 2


@pytest.mark.parametrize(
    ("file_format", "content"),
    [("json", "{bozuk"), ("json", '{"x": 1}'), ("json", "[]"), ("csv", "make,model\nA,B\n")],
)
def test_unreadable_import_file_is_rejected(
    admin: TestClient, file_format: str, content: str
) -> None:
    response = admin.post(IMPORT_URL, json={"format": file_format, "content": content})
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_import_file"


def test_import_requires_platform_admin(auth_app: FastAPI, engine: Engine) -> None:
    client, _ = create_user(auth_app, "a@example.com", RoleName.TECHNICAL_EDITOR)
    response = client.post(
        IMPORT_URL,
        json={"format": "json", "content": json.dumps(fixture_rows()), "dry_run": False},
    )
    assert response.status_code == 403
    assert _catalog_size(engine) == (0, 0, 0)
