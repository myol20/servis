import uuid
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.fixtures.seed_demo import (
    MECHANIC_EMAIL,
    seed_demo_catalog,
    seed_demo_chronic,
    seed_demo_history,
)
from app.models import (
    CaseAssignment,
    Consent,
    DiagnosticCase,
    FaultKnowledge,
    MaintenanceRecord,
    RepairOutcome,
    RoleName,
    User,
)
from app.models.enums import ReviewStatus
from app.services.chronic import ChronicFaults
from tests.case_helpers import CASES
from tests.helpers import create_user, db_session
from tests.vehicle_helpers import API, count

EMAIL = "sahip@example.com"
USTA = "usta@example.com"
AC = "SENTETİK Klima soğutma kaydı"
BRAKE = "SENTETİK Ön fren sesi kaydı"
START = "SENTETİK Zor çalışma kaydı"


def seed_all(app: FastAPI, engine: Engine, mechanic_email: str | None = None) -> int:
    settings = app.state.settings
    with db_session(engine) as db:
        seed_demo_catalog(db, settings)
        seed_demo_history(db, settings, EMAIL)
        return seed_demo_chronic(db, settings, EMAIL, mechanic_email)


@pytest.fixture
def owner(auth_app: FastAPI, engine: Engine) -> TestClient:
    client, _ = create_user(auth_app, EMAIL)
    assert seed_all(auth_app, engine) == 5
    return client


def cases(client: TestClient) -> dict[str, dict[str, Any]]:
    items = client.get(CASES).json()["items"]
    return {item["description"].removeprefix("Örnek kayıt: "): item for item in items}


def test_history_shows_labelled_chronic_faults(owner: TestClient) -> None:
    found = {text: item["chronic_fault"] for text, item in cases(owner).items()}
    assert {text: fault and fault["title"] for text, fault in found.items()} == {
        "Klima soğutmuyor.": AC,
        "Fren yaparken ses geliyor.": BRAKE,
        "Araç sabahları zor çalışıyor.": START,
        "Kasisten geçerken süspansiyondan ses geliyor.": None,
        "Yakıt tüketimi arttı.": None,
    }
    for fault in filter(None, found.values()):
        assert fault["is_synthetic"] is True
        assert fault["note"].startswith("SENTETİK demo notu")

    item = cases(owner)["Klima soğutmuyor."]
    detail = owner.get(f"{CASES}/{item['id']}").json()
    assert detail["chronic_fault"] == item["chronic_fault"]

    linked = []
    for vehicle in owner.get(f"{API}/vehicles").json()["items"]:
        records = owner.get(f"{API}/vehicles/{vehicle['id']}/maintenance-records").json()["items"]
        linked += [
            (r["maintenance_type"], r["chronic_fault"]["title"])
            for r in records
            if r["chronic_fault"]
        ]
    assert sorted(linked) == [("battery", START), ("brakes", BRAKE)]


def test_chronic_label_does_not_open_a_critical_case(owner: TestClient) -> None:
    item = cases(owner)["Fren yaparken ses geliyor."]
    assert item["severity"] == "urgent"
    detail = owner.get(f"{CASES}/{item['id']}").json()
    assert detail["triage"]["diagnosis_allowed"] is False
    assert detail["triage"]["safe_checks"] == []
    evaluated = owner.post(f"{CASES}/{item['id']}/evaluate").json()
    assert evaluated["status"] == "blocked"
    assert evaluated["possible_causes"] == []


def test_seed_is_repeatable_and_completes_old_records(
    owner: TestClient, auth_app: FastAPI, engine: Engine
) -> None:
    tables = (FaultKnowledge, RepairOutcome, CaseAssignment, Consent, DiagnosticCase, User)
    before = [count(engine, table) for table in tables]
    assert seed_all(auth_app, engine) == 0
    assert [count(engine, table) for table in tables] == before

    # Records created before the chronic seed existed have no links yet.
    with db_session(engine) as db:
        db.query(RepairOutcome).delete()
        db.query(MaintenanceRecord).update({"fault_id": None})
        db.commit()
    assert seed_all(auth_app, engine) == 5
    with db_session(engine) as db:
        account = db.query(User).filter_by(email=MECHANIC_EMAIL).one()
        assert account.status == "suspended"


def test_disputed_or_withdrawn_fault_is_not_shown(owner: TestClient, engine: Engine) -> None:
    ac, start = cases(owner)["Klima soğutmuyor."], cases(owner)["Araç sabahları zor çalışıyor."]
    with db_session(engine) as db:
        outcome = db.query(RepairOutcome).filter_by(case_id=uuid.UUID(ac["id"])).one()
        outcome.customer_disputed_at = outcome.customer_confirmed_at
        outcome.customer_confirmed = False
        outcome.customer_confirmed_at = None
        fault = db.query(FaultKnowledge).filter_by(title=START).one()
        fault.review_status = ReviewStatus.DEPRECATED.value
        db.commit()
    assert cases(owner)["Klima soğutmuyor."]["chronic_fault"] is None
    assert owner.get(f"{CASES}/{start['id']}").json()["chronic_fault"] is None
    assert cases(owner)["Fren yaparken ses geliyor."]["chronic_fault"]["title"] == BRAKE


def test_synthetic_faults_stay_out_of_production(owner: TestClient, engine: Engine) -> None:
    ids = [uuid.UUID(item["id"]) for item in cases(owner).values()]
    with db_session(engine) as db:
        assert len(ChronicFaults(db, allow_synthetic=True).by_case(ids)) == 3
        assert ChronicFaults(db, allow_synthetic=False).by_case(ids) == {}


def test_mechanic_sees_the_badge_only_with_both_scopes(
    owner: TestClient, auth_app: FastAPI, engine: Engine
) -> None:
    mechanic, _ = create_user(auth_app, USTA, RoleName.MECHANIC)
    inbox = f"{API}/mechanic/cases"
    assert mechanic.get(inbox).json()["items"] == []
    # The records of the locked demo account move to the given mechanic.
    assert seed_all(auth_app, engine, USTA) == 0
    items = mechanic.get(inbox).json()["items"]
    assert {item["chronic_fault"]["title"] for item in items} == {AC, BRAKE, START}
    assert all(set(item["shared_scopes"]) == {"symptoms", "vehicle"} for item in items)

    case_id = cases(owner)["Klima soğutmuyor."]["id"]
    [assignment] = owner.get(f"{CASES}/{case_id}/assignments").json()
    for scopes in (["symptoms"], ["vehicle"]):
        shared = owner.post(
            f"{CASES}/{case_id}/assignments/{assignment['id']}/shares",
            json={"scopes": scopes, "policy_version": assignment["policy_version"]},
        )
        assert shared.status_code == 200, shared.text
        visible = {i["case_id"]: i["chronic_fault"] for i in mechanic.get(inbox).json()["items"]}
        assert visible[case_id] is None
        assert mechanic.get(f"{inbox}/{case_id}").json()["chronic_fault"] is None

    stranger, _ = create_user(auth_app, "baska-usta@example.com", RoleName.MECHANIC)
    assert stranger.get(inbox).json()["items"] == []
    assert stranger.get(f"{inbox}/{case_id}").status_code == 404


def test_seed_rejects_an_unusable_mechanic_account(
    owner: TestClient, auth_app: FastAPI, engine: Engine
) -> None:
    create_user(auth_app, "baska@example.com")
    for email in ("yok@example.com", EMAIL, "baska@example.com"):
        with pytest.raises(RuntimeError):
            seed_all(auth_app, engine, email)
