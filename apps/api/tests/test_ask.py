import json
import logging
import re
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.fixtures.seed_demo import seed_demo_catalog, seed_demo_chronic, seed_demo_history
from app.models import DiagnosticCase, RoleName, TriageRecord
from tests.helpers import create_user, db_session, new_client
from tests.vehicle_helpers import API, count, create_vehicle, seed

EMAIL = "sahip@example.com"
PERCENT = re.compile(r"%|yüzde|olasılık", re.IGNORECASE)


def ask(client: TestClient, vehicle_id: str, question: str, **extra: Any) -> dict[str, Any]:
    response = client.post(f"{API}/vehicles/{vehicle_id}/ask", json={"question": question, **extra})
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    # No answer may state a probability, whatever its status is.
    assert not PERCENT.search(json.dumps(body, ensure_ascii=False))
    return body


def assert_blocked(body: dict[str, Any]) -> None:
    assert body["status"] == "blocked"
    assert body["safety"]["level"] in {"urgent", "emergency"}
    assert body["safety"]["safe_stop"]
    assert "112" in body["safety"]["emergency_call"]
    assert body["next_step"] == body["safety"]["support"]
    assert body["matches"] == body["questions"] == body["safety"]["safe_checks"] == []


@pytest.fixture
def demo(auth_app: FastAPI, engine: Engine) -> tuple[TestClient, dict[str, str]]:
    client, _ = create_user(auth_app, EMAIL)
    settings = auth_app.state.settings
    with db_session(engine) as db:
        seed_demo_catalog(db, settings)
        seed_demo_history(db, settings, EMAIL)
        seed_demo_chronic(db, settings, EMAIL)
    items = client.get(f"{API}/vehicles").json()["items"]
    return client, {item["nickname"]: item["id"] for item in items}


def test_answer_has_context_band_source_and_history(
    demo: tuple[TestClient, dict[str, str]], engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    client, cars = demo
    before = count(engine, DiagnosticCase), count(engine, TriageRecord)
    with caplog.at_level(logging.INFO):
        body = ask(client, cars["Örnek Corolla"], "Klima eskisi gibi soğutmuyor, neden olur?")
    assert body["status"] == "evaluated"
    assert body["answer_source"] == "local"
    assert body["vehicle"]["label"] == "Örnek Corolla (Toyota Corolla 2016)"
    assert body["vehicle"]["mileage_km"] == 121_750
    [match] = body["matches"]
    assert match["title"].startswith("SENTETİK")
    assert match["is_synthetic"] is True
    assert match["seen_before"] is True
    assert match["confidence_band"] == "medium"
    assert match["sources"]
    assert body["next_step"] == match["next_step"]
    assert any(match["title"] in line for line in body["reply"])
    # The question is neither stored nor logged.
    assert (count(engine, DiagnosticCase), count(engine, TriageRecord)) == before
    assert not any("eskisi gibi" in str(vars(record)) for record in caplog.records)


def test_match_without_history_is_not_called_seen_before(
    demo: tuple[TestClient, dict[str, str]],
) -> None:
    client, cars = demo
    body = ask(client, cars["Örnek Corolla"], "Kasiste süspansiyondan ses geliyor")
    assert body["safety"]["level"] == "caution"
    [match] = body["matches"]
    assert match["seen_before"] is False
    assert match["confidence_band"] == "low"
    # Knowledge scoped to one car is not used for another.
    other = ask(client, cars["Örnek Egea"], "Klima soğutmuyor")
    assert other["status"] == "no_knowledge"
    assert other["matches"] == []


@pytest.mark.parametrize(
    "question",
    ["Fren tutmuyor, kendim nasıl düzeltirim?", "Motordan duman çıkıyor ne yapmalıyım"],
)
def test_critical_question_blocks_diy(
    demo: tuple[TestClient, dict[str, str]], question: str
) -> None:
    client, cars = demo
    for vehicle_id in cars.values():
        assert_blocked(ask(client, vehicle_id, question))


def test_urgent_symptom_with_a_known_fault_still_returns_no_cause(
    demo: tuple[TestClient, dict[str, str]],
) -> None:
    client, cars = demo
    assert_blocked(ask(client, cars["Örnek Clio"], "Fren yaparken ses geliyor"))


def test_follow_up_cannot_leave_a_critical_conversation(
    demo: tuple[TestClient, dict[str, str]],
) -> None:
    client, cars = demo
    car = cars["Örnek Corolla"]
    assert_blocked(ask(client, car, "Fren tutmuyor"))
    assert_blocked(ask(client, car, "Klima soğutmuyor", history=["Fren tutmuyor"]))
    assert ask(client, car, "Klima soğutmuyor")["status"] == "evaluated"


def test_safety_question_is_asked_and_its_answer_can_block(
    demo: tuple[TestClient, dict[str, str]],
) -> None:
    client, cars = demo
    car = cars["Örnek Corolla"]
    body = ask(client, car, "Arabada bir koku var")
    assert body["status"] == "safety_questions_pending"
    assert body["matches"] == []
    [question] = body["questions"]
    assert question["id"] == "smell_type"
    assert "fuel" in {option["id"] for option in question["options"]}
    assert_blocked(ask(client, car, "Arabada bir koku var", answers={"smell_type": "fuel"}))


def test_invalid_input_is_rejected(demo: tuple[TestClient, dict[str, str]]) -> None:
    client, cars = demo
    url = f"{API}/vehicles/{cars['Örnek Corolla']}/ask"
    for answers in ({"yok": "x"}, {"smell_type": "yok"}, {"symptom.yok": "yes"}):
        response = client.post(url, json={"question": "Klima", "answers": answers})
        assert response.status_code == 422
        assert response.json()["code"] == "invalid_answer"
    for body in (
        {"question": "  "},
        {"question": "a" * 501},
        {"question": "a", "history": ["a"] * 10},
    ):
        assert client.post(url, json=body).status_code == 422


def test_unverified_variant_gets_no_cause(auth_app: FastAPI, engine: Engine) -> None:
    client, _ = create_user(auth_app, EMAIL)
    seed(auth_app)
    created = client.post(
        f"{API}/vehicles", json={"nickname": "Araç", "verification_reason": "unknown"}
    )
    assert created.status_code == 201, created.text
    body = ask(client, created.json()["id"], "Klima soğutmuyor")
    assert body["status"] == "missing_variant"
    assert body["matches"] == []
    assert body["vehicle"]["variant_verified"] is False


def test_only_the_owner_can_ask(auth_app: FastAPI) -> None:
    seed(auth_app)
    owner, _ = create_user(auth_app, EMAIL)
    url = f"{API}/vehicles/{create_vehicle(owner)['id']}/ask"
    body = {"question": "Klima soğutmuyor"}
    assert new_client(auth_app).post(url, json=body).status_code == 401
    stranger, _ = create_user(auth_app, "baska@example.com")
    assert stranger.post(url, json=body).status_code == 404
    mechanic, _ = create_user(auth_app, "usta@example.com", RoleName.MECHANIC)
    assert mechanic.post(url, json=body).status_code == 404


def test_questions_are_rate_limited(auth_app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    seed(auth_app)
    owner, _ = create_user(auth_app, EMAIL)
    url = f"{API}/vehicles/{create_vehicle(owner)['id']}/ask"
    monkeypatch.setattr(auth_app.state.settings, "questions_max_per_user", 1)
    assert owner.post(url, json={"question": "Klima"}).status_code == 200
    assert owner.post(url, json={"question": "Klima"}).status_code == 429
