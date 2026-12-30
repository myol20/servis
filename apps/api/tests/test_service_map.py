import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select

from app.core.config import Settings
from app.fixtures.seed_demo import demo_stations, seed_demo_stations
from app.fixtures.seed_services import seed_synthetic_services
from app.models import Consent, ServiceBranch, ServiceCompany
from tests.helpers import create_user, db_session, error_of, new_client
from tests.vehicle_helpers import API, count

MAP = f"{API}/services/map"


@pytest.fixture
def owner(auth_app: FastAPI) -> TestClient:
    with db_session(auth_app.state.engine) as db:
        seed_synthetic_services(db, auth_app.state.settings)
    client, _ = create_user(auth_app, "sahip@example.com")
    return client


def test_map_lists_only_verified_active_branches_without_consent(
    owner: TestClient, engine: Engine
) -> None:
    response = owner.get(MAP)
    assert response.status_code == 200, response.text
    body = response.json()
    # A3 is inactive, A4 is unverified and the company of C1 is unverified.
    assert [item["name"].removeprefix("SENTETİK Şube ") for item in body["items"]] == [
        "A1",
        "A2",
        "B1",
        "B2",
        "B3",
    ]
    assert body["total"] == 5
    assert body["items"][0]["coordinates"] == {"lat": 39.009, "lon": 35.0}
    assert all(item["distance_km"] is None for item in body["items"])
    assert count(engine, Consent) == 0


def test_map_refuses_a_user_location(owner: TestClient) -> None:
    for params in ({"lat": 39.0, "lon": 35.0}, {"lat": 39.0}, {"lon": 35.0}):
        assert error_of(owner.get(MAP, params=params))[:2] == (422, "coordinates_not_accepted")


def test_map_labels_sponsored_branches_only_when_enabled(
    owner: TestClient, auth_app: FastAPI
) -> None:
    def labels() -> dict[str, str]:
        return {
            item["name"]: item["sponsored_label"]
            for item in owner.get(MAP).json()["items"]
            if item["sponsored_label"]
        }

    assert labels() == {"SENTETİK Şube B1": "Sponsorlu"}
    auth_app.state.settings.sponsored_listings_enabled = False
    assert labels() == {}


def test_map_requires_a_session(auth_app: FastAPI) -> None:
    assert new_client(auth_app).get(MAP).status_code == 401


def test_demo_stations_are_synthetic_repeatable_and_inside_the_country(
    owner: TestClient, auth_app: FastAPI, engine: Engine
) -> None:
    stations = demo_stations()["stations"]
    with db_session(engine) as db:
        assert seed_demo_stations(db, auth_app.state.settings) == len(stations)
        assert seed_demo_stations(db, auth_app.state.settings) == 0
        with pytest.raises(RuntimeError):
            seed_demo_stations(db, Settings(_env_file=None, environment="production"))
        rows = db.scalars(
            select(ServiceBranch)
            .join(ServiceCompany)
            .where(ServiceCompany.legal_name == demo_stations()["company"])
        ).all()
        assert len(rows) == len(stations)
        for branch in rows:
            assert branch.company.is_synthetic
            assert branch.name.startswith("SENTETİK ")
            assert branch.address is not None and branch.address.startswith("SENTETİK ")
            assert branch.phone is not None and branch.phone.startswith("0000 ")
            point = branch.location_geography
            assert point is not None
            assert 35.8 < point.lat < 42.2 and 25.6 < point.lon < 44.9
    assert owner.get(MAP).json()["total"] == 5 + len(stations)
