import io
import json
import logging
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select

from app.core.logging import JsonFormatter
from app.models import AuditLog, CaseSymptom, DiagnosticCase, RoleName, TriageRecord
from app.triage import default_rules
from tests.case_helpers import CASES, create_case, upload
from tests.helpers import audit_entries, create_user, db_session, error_of, new_client
from tests.vehicle_helpers import API, count, create_vehicle, seed


@pytest.fixture
def owner(auth_app: FastAPI) -> TestClient:
    seed(auth_app)
    client, _ = create_user(auth_app, "sahip@example.com")
    return client


@pytest.fixture
def vehicle_id(owner: TestClient) -> str:
    return str(create_vehicle(owner, mileage_km=42000)["id"])


def test_symptom_catalog(owner: TestClient) -> None:
    body = owner.get(f"{CASES}/symptom-catalog").json()
    assert body["rules_version"] == default_rules().version
    critical = {c["code"] for c in body["categories"] if c["critical"]}
    assert critical == set(default_rules().critical_categories)
    assert body["warning_lights"]
    assert "image/png" in body["attachment_media_types"]


def test_case_crud(owner: TestClient, vehicle_id: str, engine: Engine) -> None:
    case = create_case(
        owner,
        vehicle_id,
        description="Klima soğutmuyor",
        symptoms=[
            {"code": "ac_not_working", "severity": "low", "when": "always", "onset": "today"}
        ],
    )
    assert case["mileage_km"] == 42000
    assert case["status"] == "open"
    assert case["severity"] == "normal"
    assert case["symptoms"][0]["when"] == "always"
    assert case["triage"]["matched_rule_ids"] == ["CMF-001"]
    assert case["triage"]["rules_version"] == default_rules().version

    listed = owner.get(CASES).json()
    assert listed["total"] == 1 and listed["items"][0]["id"] == case["id"]
    assert owner.get(CASES, params={"vehicle_id": vehicle_id}).json()["total"] == 1
    assert owner.get(f"{CASES}/{case['id']}").json()["id"] == case["id"]

    updated = owner.patch(f"{CASES}/{case['id']}", json={"description": "Fren tutmuyor"})
    assert updated.status_code == 200
    assert updated.json()["severity"] == "emergency"
    assert updated.json()["triage"]["level"] == "emergency"
    assert count(engine, TriageRecord) == 2

    closed = owner.patch(f"{CASES}/{case['id']}", json={"status": "closed"}).json()
    assert closed["status"] == "closed"
    assert count(engine, TriageRecord) == 2

    assert owner.delete(f"{CASES}/{case['id']}").status_code == 204
    assert owner.get(f"{CASES}/{case['id']}").status_code == 404
    for model in (DiagnosticCase, CaseSymptom, TriageRecord):
        assert count(engine, model) == 0
    assert audit_entries(engine, "case.created")
    assert audit_entries(engine, "case.deleted")


def test_replacing_and_adding_symptoms(owner: TestClient, vehicle_id: str) -> None:
    case = create_case(owner, vehicle_id)
    url = f"{CASES}/{case['id']}"
    replaced = owner.patch(url, json={"symptoms": [{"code": "window_issue"}]}).json()
    assert [s["code"] for s in replaced["symptoms"]] == ["window_issue"]
    added = owner.post(f"{url}/symptoms", json={"symptoms": [{"code": "tire_flat"}]}).json()
    assert {s["code"] for s in added["symptoms"]} == {"window_issue", "tire_flat"}
    assert added["severity"] == "urgent"


def test_triage_endpoints_and_follow_up(owner: TestClient, vehicle_id: str) -> None:
    case = create_case(owner, vehicle_id, symptoms=[], description="Garip bir koku var")
    url = f"{CASES}/{case['id']}/triage"
    current = owner.get(url).json()
    assert current["level"] == "caution"
    questions = {q["id"] for q in current["follow_up_questions"]}
    assert "smell_type" in questions

    assert owner.post(url, json={"answers": {"smell_type": "bogus"}}).status_code == 422
    answered = owner.post(
        url, json={"answers": {"smell_type": "other", "critical_check": "none"}}
    ).json()
    assert answered["follow_up_questions"] == []
    assert owner.post(url).json()["level"] == "caution"

    escalated = owner.post(url, json={"answers": {"smell_type": "burning"}}).json()
    assert escalated["level"] == "emergency"
    assert owner.get(url).json()["id"] == escalated["id"]

    reset = owner.patch(f"{CASES}/{case['id']}", json={"description": "Klima soğutmuyor"}).json()
    assert reset["triage_answers"] == {}
    assert reset["severity"] == "normal"


@pytest.mark.parametrize(("code", "level"), [("brake_weak", "urgent"), ("smoke", "emergency")])
def test_critical_response_has_no_diy(
    owner: TestClient, vehicle_id: str, code: str, level: str
) -> None:
    case = create_case(owner, vehicle_id, symptoms=[{"code": "ac_not_working"}, {"code": code}])
    for triage in (case["triage"], owner.get(f"{CASES}/{case['id']}/triage").json()):
        assert triage["level"] == level
        assert triage["safe_checks"] == []
        assert triage["diagnosis_allowed"] is False
        assert triage["safe_stop"]
        assert "112" in triage["emergency_call"]
        assert "servis" in triage["support"]


def test_stored_critical_result_cannot_expose_safe_checks(
    owner: TestClient, vehicle_id: str, engine: Engine
) -> None:
    case = create_case(owner, vehicle_id, symptoms=[{"code": "smoke"}])
    with db_session(engine) as db:
        record = db.scalars(select(TriageRecord)).one()
        record.result_json = {
            **record.result_json,
            "safe_checks": ["sentetik"],
            "diagnosis_allowed": True,
        }
        db.commit()
    triage = owner.get(f"{CASES}/{case['id']}/triage").json()
    assert triage["safe_checks"] == []
    assert triage["diagnosis_allowed"] is False


@pytest.mark.parametrize(
    "extra",
    [
        {"symptoms": [{"code": "nope"}]},
        {"symptoms": [{"code": "smoke"}, {"code": "smoke"}]},
        {"warning_lights": ["nope"]},
        {"description": "x" * 2001},
        {"mileage_km": -1},
        {"severity": "normal"},
        {"lat": 41.0, "lon": 29.0},
    ],
)
def test_invalid_case_payloads(owner: TestClient, vehicle_id: str, extra: dict[str, Any]) -> None:
    response = owner.post(CASES, json={"vehicle_id": vehicle_id, **extra})
    assert response.status_code == 422


def test_cases_require_authentication(auth_app: FastAPI) -> None:
    client = new_client(auth_app)
    assert client.get(CASES).status_code == 401
    assert client.get(f"{CASES}/symptom-catalog").status_code == 401


@pytest.mark.parametrize("roles", [(), (RoleName.PLATFORM_ADMIN,), (RoleName.MECHANIC,)])
def test_other_users_get_404(
    auth_app: FastAPI, owner: TestClient, vehicle_id: str, roles: tuple[RoleName, ...]
) -> None:
    case = create_case(owner, vehicle_id)
    attachment = upload(owner, case["id"]).json()
    base = f"{CASES}/{case['id']}"
    file_url = f"{base}/attachments/{attachment['id']}"
    signed = owner.post(f"{file_url}/download-url").json()["url"]

    other, _ = create_user(auth_app, "diger@example.com", *roles, ip="192.0.2.20")
    missing = error_of(other.get(f"{CASES}/{uuid.uuid4()}"))
    assert missing[0] == 404
    responses = [
        other.get(base),
        other.patch(base, json={"status": "closed"}),
        other.delete(base),
        other.post(f"{base}/symptoms", json={"symptoms": [{"code": "smoke"}]}),
        other.get(f"{base}/triage"),
        other.post(f"{base}/triage"),
        other.get(f"{base}/attachments"),
        upload(other, case["id"]),
        other.patch(file_url, json={"consent_status": "revoked"}),
        other.delete(file_url),
        other.post(f"{file_url}/download-url"),
        other.get(f"{API}{signed}"),
        other.post(CASES, json={"vehicle_id": vehicle_id}),
        other.get(CASES, params={"vehicle_id": vehicle_id}),
    ]
    for response in responses:
        assert error_of(response) == missing, response.request.url
    assert other.get(CASES).json()["total"] == 0
    assert owner.get(base).json()["status"] == "open"


def test_attachment_of_another_case_is_404(owner: TestClient, vehicle_id: str) -> None:
    first = create_case(owner, vehicle_id)
    second = create_case(owner, vehicle_id)
    attachment = upload(owner, first["id"]).json()
    url = f"{CASES}/{second['id']}/attachments/{attachment['id']}/download-url"
    assert owner.post(url).status_code == 404


@pytest.fixture
def raw_logs(auth_app: FastAPI) -> Iterator[list[logging.LogRecord]]:
    records: list[logging.LogRecord] = []

    class Collector(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    handler = Collector(logging.DEBUG)
    root = logging.getLogger()
    previous = root.level
    root.setLevel(logging.DEBUG)
    root.addHandler(handler)
    try:
        yield records
    finally:
        root.removeHandler(handler)
        root.setLevel(previous)


def test_logs_contain_no_free_text_or_coordinates(
    owner: TestClient, vehicle_id: str, engine: Engine, raw_logs: list[logging.LogRecord]
) -> None:
    secret_text = "gizliserbestmetin"
    lat, lon = "41.01234", "28.97654"
    description = f"Fren tutmuyor {secret_text} {lat}, {lon}"
    case = create_case(owner, vehicle_id, description=description)
    base = f"{CASES}/{case['id']}"
    owner.patch(base, json={"description": f"{description} tekrar"})
    owner.post(f"{base}/triage")
    owner.post(CASES, json={"vehicle_id": vehicle_id, "description": description, "lat": lat})
    owner.get(CASES, params={"lat": lat, "lon": lon})
    attachment = upload(owner, case["id"]).json()
    signed = owner.post(f"{base}/attachments/{attachment['id']}/download-url").json()["url"]
    owner.get(f"{API}{signed}")
    signature = signed.split("signature=")[1]

    app_records = [r for r in raw_logs if r.name.startswith("app")]
    triage_logs = [r for r in app_records if r.getMessage() == "triage_completed"]
    assert len(triage_logs) == 3
    reserved = set(logging.makeLogRecord({}).__dict__) | {"message", "asctime"}
    for record in triage_logs:
        assert set(record.__dict__) - reserved == {
            "case_id",
            "triage_level",
            "matched_rule_ids",
            "rules_version",
        }

    stream = io.StringIO()
    formatter = JsonFormatter()
    for record in app_records:
        stream.write(formatter.format(record))
    raw = " ".join(f"{r.getMessage()} {r.__dict__}" for r in app_records)
    with db_session(engine) as db:
        audit = json.dumps([e.metadata_json for e in db.scalars(select(AuditLog))])
    for value in (secret_text, lat, lon, "Fren tutmuyor", signature):
        assert value not in raw
        assert value not in stream.getvalue()
        assert value not in audit
