from datetime import timedelta

import pytest
from fastapi import FastAPI
from sqlalchemy import Engine

from app.core.config import Settings
from app.fixtures.seed_demo import (
    demo_catalog_rows,
    demo_history,
    seed_demo_catalog,
    seed_demo_history,
)
from app.models import DiagnosticCase, MaintenanceRecord, Vehicle, VehicleVariant
from app.models.base import utcnow
from app.services.catalog_import import MAX_IMPORT_ROWS
from tests.case_helpers import CASES
from tests.helpers import create_user, db_session, new_client
from tests.vehicle_helpers import API, count, make_id, model_id, seed, variants

EMAIL = "demo@example.com"


def test_demo_catalog_rows_are_marked_and_stay_in_scope() -> None:
    catalog = demo_catalog_rows()
    assert {"Toyota", "Volkswagen", "Renault", "Ford", "Hyundai", "Fiat", "BMW"} < set(catalog)
    for rows in catalog.values():
        assert len({row["model"] for row in rows}) > 1
        assert len(rows) <= MAX_IMPORT_ROWS
        for row in rows:
            assert 2000 <= row["model_year"] <= utcnow().year
            assert "doğrulanmadı" in row["notes"]
            # Engine codes are not known from a verified source and must not be invented.
            assert "engine_code" not in row
            # ADR-003 keeps hybrid and electric vehicles out of the first scope.
            assert row["fuel_type"] in {"petrol", "diesel"}


def test_demo_seed_refuses_production(migrated_engine: Engine) -> None:
    settings = Settings(_env_file=None, environment="production")
    with db_session(migrated_engine) as db:
        with pytest.raises(RuntimeError):
            seed_demo_catalog(db, settings)
        with pytest.raises(RuntimeError):
            seed_demo_history(db, settings, EMAIL)


def test_demo_seed_is_repeatable_and_history_is_owned(auth_app: FastAPI, engine: Engine) -> None:
    seed(auth_app)
    client, _ = create_user(auth_app, EMAIL)
    settings = auth_app.state.settings
    with db_session(engine) as db:
        expected = sum(len(rows) for rows in demo_catalog_rows().values())
        assert seed_demo_catalog(db, settings) == expected
        assert seed_demo_catalog(db, settings) == 0
        with pytest.raises(RuntimeError):
            seed_demo_history(db, settings, "yok@example.com")
        assert seed_demo_history(db, settings, EMAIL) == len(demo_history())
        assert seed_demo_history(db, settings, EMAIL) == 0
    assert count(engine, VehicleVariant) == expected + 9

    corolla = model_id(client, make_id(client, "Toyota"), "Corolla")
    years = {item["model_year"] for item in variants(client, corolla, 2022)}
    assert years == {2022}

    history = {row["nickname"]: row for row in demo_history()}
    items = client.get(f"{API}/vehicles").json()["items"]
    assert {item["nickname"] for item in items} == set(history)
    for item in items:
        row = history[item["nickname"]]
        assert item["variant_status"] == "verified"
        assert item["mileage_km"] == row["mileage"][-1]["km"]
        readings = client.get(f"{API}/vehicles/{item['id']}/mileage-history").json()["items"]
        assert [r["mileage_km"] for r in readings] == [r["km"] for r in reversed(row["mileage"])]
        cases = client.get(CASES, params={"vehicle_id": item["id"]}).json()["items"]
        assert {(c["description"], c["severity"], c["status"]) for c in cases} == {
            (c["description"], c["level"], "closed" if c["closed"] else "open")
            for c in row["cases"]
        }

    with db_session(engine) as db:
        recent = utcnow() - timedelta(days=1)
        assert all(case.created_at < recent for case in db.query(DiagnosticCase))
        assert all(record.created_at < recent for record in db.query(MaintenanceRecord))
    assert count(engine, Vehicle) == len(history)

    other = new_client(auth_app)
    assert other.get(f"{API}/vehicles/{items[0]['id']}").status_code == 401
    stranger, _ = create_user(auth_app, "baska@example.com")
    assert stranger.get(f"{API}/vehicles/{items[0]['id']}").status_code == 404


def test_uncatalogued_year_goes_to_verification(auth_app: FastAPI, engine: Engine) -> None:
    client, _ = create_user(auth_app, EMAIL)
    with db_session(engine) as db:
        seed_demo_catalog(db, auth_app.state.settings)
    make = make_id(client, "Toyota")
    body = {
        "make_id": make,
        "model_id": model_id(client, make, "Corolla"),
        "model_year": 1998,
        "verification_reason": "not_listed",
        "mileage_km": 310_000,
    }
    created = client.post(f"{API}/vehicles", json=body)
    assert created.status_code == 201
    assert created.json()["variant"] is None
    assert created.json()["variant_status"] == "pending"
    assert created.json()["verification"]["selection"]["model_year"] == 1998
