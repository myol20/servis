import re
import uuid
from collections.abc import Iterator
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select

from app.models import DiagnosticCase, DiagnosticSuggestion, VehicleMake, VehicleModel
from app.models.vehicle import VehicleVariant
from app.services.diagnosis import (
    DiagnosisEngine,
    DiagnosisInput,
    DiagnosisResult,
    EngineConfig,
    KnowledgeEntry,
    KnowledgeSnapshot,
    default_config,
    load_config,
)
from app.services.diagnosis.config import CONFIG_PATH
from app.services.diagnosis.service import _response
from app.triage import SymptomInput, TriageInput, TriageLevel, default_engine
from tests.case_helpers import CASES, create_case
from tests.helpers import audit_entries, create_user, db_session, error_of, new_client
from tests.knowledge_helpers import FAULTS, Editors, editors
from tests.vehicle_helpers import count, create_vehicle

GOLDEN: list[dict[str, Any]] = yaml.safe_load(
    (Path(__file__).parent / "golden_diagnosis_set.yaml").read_text(encoding="utf-8")
)["scenarios"]
NAMESPACE = uuid.UUID("00000000-0000-4000-8000-000000000006")
FORBIDDEN_FIELD = re.compile(r"percent|probab|score|ratio|likelihood|yuzde|olasilik", re.I)


def _id(name: str) -> uuid.UUID:
    return uuid.uuid5(NAMESPACE, name)


def _variant() -> VehicleVariant:
    make = VehicleMake(id=_id("make"), name="Sentetik Marka A")
    model = VehicleModel(id=_id("model"), make_id=make.id, name="Model 1", make=make)
    return VehicleVariant(
        id=_id("variant"),
        model_id=model.id,
        model=model,
        model_year=2020,
        generation="Sentetik Nesil 1",
        body_type="Sentetik Kasa X",
        engine_code="SNT-100",
        engine_displacement=1400,
        fuel_type="petrol",
        transmission="manual",
        market="TR",
    )


VARIANT = _variant()


def entry(spec: dict[str, Any]) -> KnowledgeEntry:
    key = spec["key"]
    scope: dict[str, Any] = {"make_id": str(_id("make")), "model_id": str(_id("model"))}
    raw = spec.get("scope", {})
    if raw == "variant":
        scope["variant_id"] = str(VARIANT.id)
    elif raw == "other_model":
        scope["model_id"] = str(_id("other-model"))
    else:
        scope.update(raw)
    severity = spec.get("severity", "medium")
    content = {
        "title": spec.get("title", f"SENTETİK {key}"),
        "description": "SENTETİK yer tutucu açıklama.",
        "severity": severity,
        "verification_steps": ["SENTETİK doğrulama"],
        "safe_user_actions": [] if severity == "critical" else ["SENTETİK kullanıcı adımı"],
        "professional_actions": ["SENTETİK uzman adımı"],
        "evidence_level": spec.get("evidence_level", "medium"),
        "mileage_min_km": spec.get("mileage_min_km"),
        "mileage_max_km": spec.get("mileage_max_km"),
        "fault_codes": spec.get("fault_codes", []),
        "warning_lights": spec.get("warning_lights", []),
        "is_synthetic": True,
        "scopes": [scope],
        "symptoms": [
            {
                "code": s["code"],
                "is_primary": s.get("is_primary", False),
                "conditions": {"when": s["when"]} if "when" in s else {},
            }
            for s in spec["symptoms"]
        ],
        "sources": [
            {
                "id": str(_id(f"source-{key}")),
                "source_name": f"SENTETİK Kaynak {key}",
                "source_type": "synthetic",
                "source_url": None,
                "document_reference": f"SENTETIK-{key}",
                "published_at": "2026-01-01",
                "accessed_at": "2026-01-02",
                "license_notes": "SENTETİK lisans",
                "usage_scope": "Yalnızca test",
                "market_match_verified": False,
            }
        ],
    }
    return KnowledgeEntry(
        fault_id=_id(key),
        knowledge_version_id=_id(f"version-{key}"),
        revision=1,
        content=content,
        published_at=datetime(2026, 1, 3, tzinfo=UTC),
        status=spec.get("status", "published"),
    )


def case_input(spec: dict[str, Any], **overrides: Any) -> DiagnosisInput:
    symptoms = spec.get("symptoms", [])
    data = DiagnosisInput(
        triage=TriageInput(
            symptoms=tuple(SymptomInput(s["code"]) for s in symptoms),
            warning_lights=tuple(spec.get("warning_lights", ())),
            description=spec.get("description"),
            answers=spec.get("triage_answers", {}),
        ),
        conditions={s["code"]: s["when"] for s in symptoms if "when" in s},
        mileage_km=spec.get("mileage_km", 50000),
        fault_codes=tuple(spec.get("fault_codes", ())),
    )
    return replace(data, **overrides)


@pytest.fixture(scope="module")
def diagnosis() -> DiagnosisEngine:
    return DiagnosisEngine(default_engine(), default_config(), allow_synthetic=True)


def run(
    engine: DiagnosisEngine, data: DiagnosisInput, entries: tuple[KnowledgeEntry, ...]
) -> DiagnosisResult:
    snapshot = KnowledgeSnapshot("kb-000001" if entries else None, entries)
    return engine.evaluate(data, VARIANT, lambda: snapshot)


def _keys(value: Any) -> Iterator[str]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _keys(item)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _keys(item)


def assert_no_probability(value: Any) -> None:
    assert [key for key in _keys(value) if FORBIDDEN_FIELD.search(key)] == []
    if isinstance(value, dict):
        for item in value.values():
            assert_no_probability(item)
    elif isinstance(value, list | tuple):
        for item in value:
            assert_no_probability(item)
    else:
        assert not isinstance(value, float)
        if isinstance(value, str):
            assert "%" not in value


@pytest.mark.parametrize("scenario", GOLDEN, ids=[s["name"] for s in GOLDEN])
def test_golden_scenario(diagnosis: DiagnosisEngine, scenario: dict[str, Any]) -> None:
    entries = tuple(entry(spec) for spec in scenario["knowledge"])
    keys = {e.fault_id: spec["key"] for e, spec in zip(entries, scenario["knowledge"], strict=True)}
    data = case_input(scenario["case"])
    result = run(diagnosis, data, entries)
    expect = scenario["expect"]

    assert result.status == expect["status"]
    assert [keys[s.fault_id] for s in result.suggestions] == expect["causes"]
    if "bands" in expect:
        assert [s.confidence_band.value for s in result.suggestions] == expect["bands"]
    if "message" in expect:
        assert expect["message"] in result.message
    questions = expect.get("questions")
    if questions == "none":
        assert result.questions == ()
    elif questions == "some":
        assert result.questions
    elif questions:
        assert [q.id for q in result.questions] == questions
    assert len(result.questions) <= 3
    assert result.referral
    assert result.engine_version == diagnosis.version

    for index, suggestion in enumerate(result.suggestions, start=1):
        assert suggestion.rank == index
        assert suggestion.why_matched and suggestion.sources and suggestion.explanation
        assert suggestion.next_step
        assert suggestion.confidence_band.value in {"low", "medium", "high"}

    # Determinism: repeated runs and reordered knowledge give identical output.
    assert run(diagnosis, data, entries) == result
    assert run(diagnosis, data, tuple(reversed(entries))) == result
    assert_no_probability(asdict(result))
    assert_no_probability(_response(_id("case"), result).model_dump(mode="json"))


def test_safety_gate_runs_before_knowledge(diagnosis: DiagnosisEngine) -> None:
    def forbidden() -> KnowledgeSnapshot:
        raise AssertionError("knowledge consulted for a blocked case")

    data = case_input({"symptoms": [{"code": "smoke"}]})
    result = diagnosis.evaluate(data, VARIANT, forbidden)
    assert result.status == "blocked"
    assert result.suggestions == ()

    pending = diagnosis.evaluate(case_input({"symptoms": [{"code": "unsure"}]}), VARIANT, forbidden)
    assert pending.status == "safety_questions_pending"

    stored = diagnosis.evaluate(
        case_input({"symptoms": [{"code": "interior_rattle"}]}),
        VARIANT,
        forbidden,
        stored_level=TriageLevel.EMERGENCY,
    )
    assert stored.status == "blocked"
    assert stored.safety.level is TriageLevel.EMERGENCY


def test_answers_pass_through_safety_gate(diagnosis: DiagnosisEngine) -> None:
    entries = (entry({"key": "a", "symptoms": [{"code": "interior_rattle", "is_primary": True}]}),)
    data = case_input(
        {"symptoms": [{"code": "interior_rattle"}]}, answers={"symptom.brake_failure": "yes"}
    )
    result = run(diagnosis, data, entries)
    assert result.status == "blocked"
    assert result.suggestions == ()


def test_answer_resolves_insufficient_data(diagnosis: DiagnosisEngine) -> None:
    scenario = next(s for s in GOLDEN if s["name"] == "insufficient_symptom_asks_question")
    entries = tuple(entry(spec) for spec in scenario["knowledge"])
    data = case_input(scenario["case"], answers={"symptom.suspension_noise": "yes"})
    result = run(diagnosis, data, entries)
    assert result.status == "evaluated"
    assert all(q.id != "symptom.suspension_noise" for q in result.questions)


def test_normalizer_reads_description_and_codes(diagnosis: DiagnosisEngine) -> None:
    data = case_input(
        {"description": "Klima çalışmıyor, cihaz P0300 verdi", "fault_codes": [" snt-9 "]}
    )
    case = diagnosis.normalizer.normalize(data)
    assert [s.code for s in case.symptoms] == ["ac_not_working"]
    assert case.symptoms[0].inferred
    assert case.fault_codes == {"SNT-9", "P0300"}


def test_missing_variant_and_synthetic_outside_dev(diagnosis: DiagnosisEngine) -> None:
    entries = (entry({"key": "a", "symptoms": [{"code": "interior_rattle", "is_primary": True}]}),)
    data = case_input({"symptoms": [{"code": "interior_rattle"}]})
    snapshot = KnowledgeSnapshot("kb-000001", entries)
    assert diagnosis.evaluate(data, None, lambda: snapshot).status == "missing_variant"
    production = DiagnosisEngine(default_engine(), default_config(), allow_synthetic=False)
    assert run(production, data, entries).status == "no_knowledge"


def test_mileage_outside_range_is_a_caveat(diagnosis: DiagnosisEngine) -> None:
    spec = {
        "key": "a",
        "scope": "variant",
        "mileage_min_km": 100000,
        "symptoms": [{"code": "interior_rattle", "is_primary": True}],
    }
    result = run(diagnosis, case_input({"symptoms": [{"code": "interior_rattle"}]}), (entry(spec),))
    [suggestion] = result.suggestions
    assert suggestion.confidence_band.value == "low"
    assert [c.rule for c in suggestion.caveats] == ["contradiction.mileage"]


def test_config_changes_behaviour_and_version(tmp_path: Path, diagnosis: DiagnosisEngine) -> None:
    raw = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    raw["thresholds"]["medium_score"] = 79
    path = tmp_path / "engine.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    tuned = DiagnosisEngine(default_engine(), load_config(path), allow_synthetic=True)
    entries = (
        entry(
            {
                "key": "a",
                "scope": "variant",
                "symptoms": [{"code": "interior_rattle", "is_primary": True}],
            }
        ),
    )
    data = case_input({"symptoms": [{"code": "interior_rattle"}]})
    assert run(diagnosis, data, entries).suggestions[0].confidence_band.value == "medium"
    assert run(tuned, data, entries).suggestions[0].confidence_band.value == "low"
    assert tuned.version != diagnosis.version

    raw["thresholds"]["max_questions"] = 4
    with pytest.raises(ValidationError):
        EngineConfig.model_validate(raw)


# API


@pytest.fixture
def kb(auth_app: FastAPI) -> Editors:
    return editors(auth_app)


@pytest.fixture
def owner(auth_app: FastAPI) -> TestClient:
    client, _ = create_user(auth_app, "sahip@example.com", ip="192.0.2.20")
    return client


def _evaluate(client: TestClient, case_id: str, **body: Any) -> dict[str, Any]:
    response = client.post(f"{CASES}/{case_id}/evaluate", json=body)
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def test_evaluate_persists_versioned_suggestions(kb: Editors, owner: TestClient) -> None:
    fault_id = kb.published(
        evidence_level="high",
        fault_codes=["SNT-001"],
        scopes=[{"make_id": kb.make, "model_id": kb.model, "variant_id": kb.variant["id"]}],
    )
    kb.create(title="SENTETİK Taslak")
    vehicle = create_vehicle(owner, variant_id=kb.variant["id"])
    case = create_case(owner, vehicle["id"], symptoms=[{"code": "interior_rattle"}])

    result = _evaluate(owner, case["id"], fault_codes=["snt-001"])
    assert result["status"] == "evaluated"
    [cause] = result["possible_causes"]
    assert cause["fault_id"] == fault_id
    assert cause["confidence_band"] == "high"
    assert cause["source_ids"] == [s["id"] for s in cause["sources"]]
    assert "license_notes" not in cause["sources"][0]
    assert result["kb_version"] == "kb-000001"
    assert_no_probability(result)

    assert _evaluate(owner, case["id"], fault_codes=["SNT-001"]) == result

    with db_session(kb.app.state.engine) as db:
        rows = list(db.scalars(select(DiagnosticSuggestion)))
    assert len(rows) == 2
    assert len({r.evaluation_id for r in rows}) == 2
    for row in rows:
        assert row.engine_version == result["engine_version"]
        assert row.kb_version == "kb-000001"
        assert str(row.knowledge_version_id) == cause["knowledge_version_id"]
    assert len(audit_entries(kb.app.state.engine, "case.evaluated")) == 2

    response = kb.author.post(f"{FAULTS}/{fault_id}/deprecate", json={"reason": "SENTETİK"})
    assert response.status_code == 200, response.text
    after = _evaluate(owner, case["id"])
    assert after["status"] == "no_knowledge"
    assert after["possible_causes"] == []

    assert owner.delete(f"{CASES}/{case['id']}").status_code == 204
    assert count(kb.app.state.engine, DiagnosticSuggestion) == 0


def test_evaluate_blocks_emergency(kb: Editors, owner: TestClient) -> None:
    kb.published()
    vehicle = create_vehicle(owner, variant_id=kb.variant["id"])
    case = create_case(
        owner,
        vehicle["id"],
        symptoms=[{"code": "interior_rattle"}, {"code": "brake_failure"}],
    )
    response = owner.post(f"{CASES}/{case['id']}/evaluate")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "blocked"
    assert body["safety"]["level"] == "emergency"
    assert body["possible_causes"] == []
    assert count(kb.app.state.engine, DiagnosticSuggestion) == 0


def test_evaluate_respects_stored_blocking_level(kb: Editors, owner: TestClient) -> None:
    kb.published()
    vehicle = create_vehicle(owner, variant_id=kb.variant["id"])
    case = create_case(owner, vehicle["id"], symptoms=[{"code": "interior_rattle"}])
    with db_session(kb.app.state.engine) as db:
        row = db.get(DiagnosticCase, uuid.UUID(case["id"]))
        assert row is not None
        row.severity = "urgent"
        db.commit()
    assert _evaluate(owner, case["id"])["status"] == "blocked"


def test_evaluate_requires_ownership(kb: Editors, owner: TestClient) -> None:
    vehicle = create_vehicle(owner, variant_id=kb.variant["id"])
    case = create_case(owner, vehicle["id"])
    path = f"{CASES}/{case['id']}/evaluate"
    other, _ = create_user(kb.app, "diger@example.com", ip="192.0.2.21")
    assert error_of(other.post(path))[0] == 404
    assert error_of(owner.post(f"{CASES}/{uuid.uuid4()}/evaluate"))[0] == 404
    assert error_of(new_client(kb.app).post(path))[0] == 401
    assert error_of(owner.post(path, json={"answers": {"symptom.nope": "yes"}}))[:2] == (
        422,
        "invalid_diagnosis_answer",
    )
    assert error_of(owner.post(path, json={"fault_codes": ["!"]}))[0] == 422
    empty = _evaluate(owner, case["id"])
    assert empty["status"] == "no_knowledge"
    assert empty["kb_version"] is None
