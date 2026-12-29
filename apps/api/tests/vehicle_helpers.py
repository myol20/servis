import json
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select

from app.fixtures.seed import seed_synthetic_catalog, synthetic_catalog
from app.models import Base
from tests.helpers import db_session

API = "/api/v1"


def fixture_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = json.loads(synthetic_catalog())["variants"]
    return rows


def seed(app: FastAPI) -> None:
    with db_session(app.state.engine) as db:
        report = seed_synthetic_catalog(db, app.state.settings)
    assert report.failed_rows == 0


def count(engine: Engine, model: type[Base]) -> int:
    with db_session(engine) as db:
        return db.scalar(select(func.count()).select_from(model)) or 0


def make_id(client: TestClient, name: str = "Sentetik Marka A") -> str:
    items = client.get(f"{API}/vehicle-catalog/makes").json()["items"]
    return str(next(item["id"] for item in items if item["name"] == name))


def model_id(client: TestClient, make: str, name: str = "Model 1") -> str:
    items = client.get(f"{API}/vehicle-catalog/models", params={"make_id": make}).json()["items"]
    return str(next(item["id"] for item in items if item["name"] == name))


def variants(client: TestClient, model: str, year: int | None = None) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"model_id": model}
    if year is not None:
        params["year"] = year
    items: list[dict[str, Any]] = client.get(
        f"{API}/vehicle-catalog/variants", params=params
    ).json()["items"]
    return items


def first_variant(client: TestClient) -> tuple[str, str, dict[str, Any]]:
    make = make_id(client)
    model = model_id(client, make)
    return make, model, variants(client, model, 2020)[0]


def create_vehicle(client: TestClient, **extra: Any) -> dict[str, Any]:
    make, model, variant = first_variant(client)
    body = {"make_id": make, "model_id": model, "variant_id": variant["id"], **extra}
    response = client.post(f"{API}/vehicles", json=body)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result
