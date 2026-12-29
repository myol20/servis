import json
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, inspect, select
from sqlalchemy.exc import IntegrityError

from app.ml.privacy import KnownIdentifiers, scan
from app.models import (
    AnalyticsEvent,
    AnalyticsSubject,
    Consent,
    DiagnosticCase,
    DiagnosticSuggestion,
    RoleName,
)
from app.models.analytics import VALUE_RANGES
from app.models.enums import AnalyticsEventType as Event
from app.repositories.analytics import ANALYTICS_POLICY_VERSION
from app.services.analytics import AnalyticsRecorder, pseudonym
from tests.case_helpers import CASES, create_case
from tests.feedback_helpers import scenario
from tests.helpers import audit_entries, create_user, db_session, new_client
from tests.test_mechanic import DESCRIPTION, PHONE, World
from tests.test_mechanic import world as world
from tests.test_privacy import EXPORT, delete_account
from tests.test_services import APPOINTMENTS, MANAGE, allow_location, approved, nearby, next_weekday
from tests.vehicle_helpers import API, count, create_vehicle

CONSENT = f"{API}/consents/analytics"
KPIS = f"{API}/admin/pilot/kpis"
VIN = "SNTETKTEST0001234"
LAT, LON = 39.123456, 35.654321
COLUMNS = {"id", "subject_ref", "case_ref", "event_type", "value", "created_at"}


def grant(client: TestClient) -> Any:
    return client.post(CONSENT, json={"granted": True, "policy_version": ANALYTICS_POLICY_VERSION})


def events(engine: Engine) -> list[AnalyticsEvent]:
    with db_session(engine) as db:
        return list(db.scalars(select(AnalyticsEvent).order_by(AnalyticsEvent.created_at)))


def review(client: TestClient, case_id: str, kind: str = "routing", failed: bool = False) -> Any:
    return client.post(
        f"{API}/admin/pilot/cases/{case_id}/reviews", json={"kind": kind, "failed": failed}
    )


def vehicle_of(world: World) -> str:
    with db_session(world.engine) as db:
        case = db.get(DiagnosticCase, uuid.UUID(world.case_id))
        assert case is not None
        return str(case.vehicle_id)


def book(world: World, case_id: str) -> str:
    draft = {
        "case_id": case_id,
        "branch_id": str(world.branch),
        "requested_at": next_weekday(),
        "share_fields": ["vehicle", "symptoms", "description", "phone"],
    }
    response = world.owner.post(APPOINTMENTS, json=approved(world.owner, draft))
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def decide(world: World, appointment_id: str, decision: str = "confirm") -> None:
    url = f"{MANAGE}/branches/{world.branch}/appointments/{appointment_id}"
    response = world.manager.patch(url, json={"decision": decision})
    assert response.status_code == 200, response.text


def kpis(client: TestClient, **params: str) -> dict[str, dict[str, Any]]:
    response = client.get(KPIS, params=params)
    assert response.status_code == 200, response.text
    return {kpi["key"]: kpi for kpi in response.json()["kpis"]}


def test_events_contain_no_pii_vin_or_coordinates(world: World) -> None:
    assert grant(world.owner).status_code == 200
    vehicle = create_vehicle(world.owner, vin=VIN, plate="00ZZ5678", nickname="Sentetik Takma")
    description = f"{DESCRIPTION} {VIN} {LAT}, {LON}"
    case_id = create_case(world.owner, vehicle["id"], description=description)["id"]
    allow_location(world.owner)
    assert nearby(world.owner, lat=LAT, lon=LON).status_code == 200
    decide(world, book(world, case_id))
    assert world.owner.post(f"{CASES}/{case_id}/satisfaction", json={"score": 4}).status_code == 204
    assert review(world.admin, case_id, "triage").status_code == 204

    assert {column["name"] for column in inspect(world.engine).get_columns("analytics_events")} == (
        COLUMNS
    )
    stored = events(world.engine)
    assert sorted(event.event_type for event in stored) == sorted(
        [
            "case_created",
            "appointment_requested",
            "appointment_confirmed",
            "satisfaction",
            "triage_review",
        ]
    )
    identifiers = [
        "sahip@example.com",
        "Sentetik Kullanıcı",
        "Sentetik Takma",
        PHONE,
        VIN,
        "00ZZ5678",
        str(world.owner_id),
        world.owner_id.hex,
        case_id,
        uuid.UUID(case_id).hex,
        vehicle["id"],
        str(world.branch),
        str(LAT),
        str(LON),
        DESCRIPTION,
    ]
    known = KnownIdentifiers(identifiers)
    for event in stored:
        payload = {
            "subject_ref": event.subject_ref,
            "case_ref": event.case_ref,
            "event_type": event.event_type,
            "value": event.value,
        }
        assert re.fullmatch(r"subject_[a-p]{32}", event.subject_ref)
        assert re.fullmatch(r"case_[a-p]{32}", event.case_ref)
        assert scan(payload, known) == set()
        dumped = json.dumps(payload)
        for identifier in identifiers:
            assert identifier not in dumped
    assert len({event.subject_ref for event in stored}) == 1
    assert len({event.case_ref for event in stored}) == 1

    dashboard = world.admin.get(KPIS).text
    for event in stored:
        assert event.subject_ref not in dashboard and event.case_ref not in dashboard


def test_inputs_reject_extra_personal_fields(world: World) -> None:
    grant(world.owner)
    url = f"{CASES}/{world.case_id}/satisfaction"
    for body in ({"score": 3, "vin": VIN}, {"score": 3, "lat": LAT}, {"score": 6}, {"score": "3"}):
        assert world.owner.post(url, json=body).status_code == 422
    extra = world.admin.post(
        f"{API}/admin/pilot/cases/{world.case_id}/reviews",
        json={"kind": "routing", "failed": True, "note": "serbest metin"},
    )
    assert extra.status_code == 422
    assert count(world.engine, AnalyticsEvent) == 0


def test_value_ranges_are_enforced(world: World) -> None:
    grant(world.owner)
    assert set(VALUE_RANGES) == set(Event)
    with db_session(world.engine) as db:
        recorder = AnalyticsRecorder(db)
        case_id = uuid.UUID(world.case_id)
        with pytest.raises(ValueError, match="carries no value"):
            recorder.record(world.owner_id, case_id, Event.CASE_CREATED, 1)
        with pytest.raises(ValueError, match="out of range"):
            recorder.record(world.owner_id, case_id, Event.SATISFACTION, 9)
        with pytest.raises(ValueError, match="out of range"):
            recorder.record(world.owner_id, case_id, Event.SATISFACTION, 4.5)  # type: ignore[arg-type]
        subject = db.scalars(select(AnalyticsSubject)).one()
        db.add(
            AnalyticsEvent(
                subject_ref=subject.subject_ref,
                case_ref=pseudonym(subject.pseudonym_key, "case", case_id),
                event_type="satisfaction",
                value=None,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()


def test_no_events_without_analytics_consent(world: World) -> None:
    assert world.owner.get(CONSENT).json()["granted"] is False
    case_id = create_case(world.owner, vehicle_of(world))["id"]
    decide(world, book(world, case_id))
    response = world.owner.post(f"{CASES}/{case_id}/satisfaction", json={"score": 5})
    assert response.status_code == 409
    assert response.json()["code"] == "analytics_consent_required"
    assert review(world.admin, case_id).status_code == 409
    scenario(world).confirm()
    assert count(world.engine, AnalyticsEvent) == 0


def test_withdrawal_erases_events_and_stops_collection(world: World) -> None:
    assert grant(world.owner).json()["granted"] is True
    assert grant(world.owner).json()["granted"] is True
    assert count(world.engine, AnalyticsSubject) == 1
    vehicle_id = vehicle_of(world)
    create_case(world.owner, vehicle_id)
    [first] = events(world.engine)

    assert world.owner.delete(CONSENT).status_code == 204
    assert world.owner.get(CONSENT).json()["granted"] is False
    assert count(world.engine, AnalyticsEvent) == 0
    assert count(world.engine, AnalyticsSubject) == 0
    create_case(world.owner, vehicle_id)
    decide(world, world.appointment_id)
    assert count(world.engine, AnalyticsEvent) == 0

    grant(world.owner)
    create_case(world.owner, vehicle_id)
    [second] = events(world.engine)
    assert second.subject_ref != first.subject_ref
    assert len(audit_entries(world.engine, "consent.analytics_granted")) == 2
    assert len(audit_entries(world.engine, "consent.analytics_withdrawn")) == 1


def test_consent_must_be_explicit_and_current(world: World) -> None:
    refused = world.owner.post(
        CONSENT, json={"granted": False, "policy_version": ANALYTICS_POLICY_VERSION}
    )
    assert refused.status_code == 403
    outdated = world.owner.post(CONSENT, json={"granted": True, "policy_version": "eski"})
    assert outdated.status_code == 409
    grant(world.owner)
    with db_session(world.engine) as db:
        row = db.scalars(select(Consent).where(Consent.purpose == "analytics")).one()
        row.policy_version = "eski"
        db.commit()
    create_case(world.owner, vehicle_of(world))
    assert count(world.engine, AnalyticsEvent) == 0


def test_outcome_flow_records_resolution_and_top3(world: World) -> None:
    grant(world.owner)
    case = scenario(world)
    suggestion_id = case.suggestion()
    with db_session(world.engine) as db:
        suggestion = db.get(DiagnosticSuggestion, uuid.UUID(suggestion_id))
        assert suggestion is not None
        suggestion.created_at = datetime.now(UTC) - timedelta(hours=1)
        db.commit()
    case.confirm()
    stored = {event.event_type: event.value for event in events(world.engine)}
    assert stored["repair_outcome"] == 1
    assert stored["top3_result"] == 1


def test_mechanic_appointment_decision_is_recorded(world: World) -> None:
    grant(world.owner)
    mechanic, _ = world.working()
    response = mechanic.patch(f"{world.url}/appointment", json={"decision": "reject"})
    assert response.status_code in {200, 204}, response.text
    [event] = events(world.engine)
    assert event.event_type == "appointment_rejected"
    assert event.value is not None and event.value >= 0


def test_disputed_outcome_counts_as_unresolved(world: World) -> None:
    grant(world.owner)
    scenario(world).confirm("dispute")
    assert [(e.event_type, e.value) for e in events(world.engine)] == [("repair_outcome", 0)]


def test_manual_inputs_are_once_per_case_and_role_bound(world: World) -> None:
    grant(world.owner)
    url = f"{CASES}/{world.case_id}/satisfaction"
    stranger, _ = create_user(world.app, "yabanci@example.com")
    assert stranger.post(url, json={"score": 1}).status_code == 404
    assert world.owner.post(url, json={"score": 3}).status_code == 204
    assert world.owner.post(url, json={"score": 5}).json()["code"] == "already_recorded"

    assert review(world.owner, world.case_id).status_code == 403
    assert review(world.admin, str(uuid.uuid4())).status_code == 404
    editor, _ = create_user(world.app, "editor@example.com", RoleName.TECHNICAL_EDITOR)
    assert review(editor, world.case_id, "triage", True).status_code == 204
    assert review(world.admin, world.case_id, "triage").status_code == 409
    assert len(audit_entries(world.engine, "pilot.review_recorded")) == 1


def test_case_vehicle_and_account_deletion_remove_events(world: World) -> None:
    grant(world.owner)
    vehicle_id = vehicle_of(world)
    case_id = create_case(world.owner, vehicle_id)["id"]
    assert world.owner.delete(f"{CASES}/{case_id}").status_code == 204
    assert count(world.engine, AnalyticsEvent) == 0

    other = create_vehicle(world.owner)["id"]
    create_case(world.owner, other)
    assert world.owner.delete(f"{API}/vehicles/{other}").status_code == 204
    assert count(world.engine, AnalyticsEvent) == 0

    create_case(world.owner, vehicle_id)
    exported = world.owner.get(EXPORT)
    assert exported.json()["analytics_events"][0]["event_type"] == "case_created"
    assert "pseudonym_key" not in exported.text
    assert delete_account(world.owner).status_code == 204
    assert count(world.engine, AnalyticsEvent) == 0
    assert count(world.engine, AnalyticsSubject) == 0


def test_dashboard_requires_platform_admin(world: World) -> None:
    assert new_client(world.app).get(KPIS).status_code == 401
    assert world.owner.get(KPIS).status_code == 403
    assert world.manager.get(KPIS).status_code == 403
    response = world.admin.get(KPIS)
    assert response.headers["Cache-Control"] == "private, no-store"
    body = response.json()
    assert body["event_count"] == 0 and body["participant_count"] == 0
    for kpi in body["kpis"]:
        assert kpi["value"] is None and kpi["sample_size"] == 0
        assert kpi["target"] == (0 if kpi["key"] == "triage_misses" else None)


def _seed_events(
    app: FastAPI, email: str, moment: datetime, rows: list[tuple[str, Event, int | None]]
) -> None:
    client, user_id = create_user(app, email)
    assert grant(client).status_code == 200
    with db_session(app.state.engine) as db:
        subject = db.scalars(
            select(AnalyticsSubject)
            .join(Consent, Consent.id == AnalyticsSubject.consent_id)
            .where(Consent.user_id == user_id)
        ).one()
        for name, kind, value in rows:
            db.add(
                AnalyticsEvent(
                    subject_ref=subject.subject_ref,
                    case_ref=pseudonym(subject.pseudonym_key, "case", name),
                    event_type=kind.value,
                    value=value,
                    created_at=moment,
                )
            )
        db.commit()


def test_kpis_match_hand_computed_synthetic_data(auth_app: FastAPI) -> None:
    admin, _ = create_user(auth_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    start = datetime(2026, 1, 5, tzinfo=UTC)
    end = start + timedelta(days=7)
    inside = start + timedelta(days=1)
    _seed_events(
        auth_app,
        "bir@example.com",
        inside,
        [
            ("a", Event.CASE_CREATED, None),
            ("a", Event.APPOINTMENT_REQUESTED, None),
            ("a", Event.APPOINTMENT_CONFIRMED, 600),
            ("a", Event.APPOINTMENT_CONFIRMED, 1200),
            ("a", Event.REPAIR_OUTCOME, 1),
            ("a", Event.TOP3_RESULT, 1),
            ("a", Event.SATISFACTION, 5),
            ("a", Event.ROUTING_REVIEW, 0),
            ("a", Event.TRIAGE_REVIEW, 0),
            ("b", Event.CASE_CREATED, None),
            ("b", Event.APPOINTMENT_REJECTED, 3000),
            ("b", Event.REPAIR_OUTCOME, 0),
            ("b", Event.TOP3_RESULT, 0),
            ("b", Event.SATISFACTION, 2),
            ("b", Event.ROUTING_REVIEW, 1),
            ("b", Event.TRIAGE_REVIEW, 1),
            # Confirmed for a case created before consent: not part of the cohort.
            ("eski", Event.APPOINTMENT_CONFIRMED, 1800),
        ],
    )
    _seed_events(
        auth_app,
        "iki@example.com",
        inside,
        [
            ("c", Event.CASE_CREATED, None),
            ("c", Event.REPAIR_OUTCOME, 1),
            ("c", Event.TOP3_RESULT, 1),
            ("c", Event.SATISFACTION, 5),
            ("c", Event.ROUTING_REVIEW, 0),
            ("d", Event.CASE_CREATED, None),
            ("d", Event.ROUTING_REVIEW, 0),
        ],
    )
    _seed_events(
        auth_app,
        "disarida@example.com",
        end,
        [("e", Event.CASE_CREATED, None), ("e", Event.SATISFACTION, 1)],
    )
    with db_session(auth_app.state.engine) as db:
        # An orphaned event without an active subject is ignored.
        db.add(
            AnalyticsEvent(
                subject_ref=pseudonym(b"x" * 32, "subject", "yetim"),
                case_ref=pseudonym(b"x" * 32, "case", "yetim"),
                event_type="satisfaction",
                value=1,
                created_at=inside,
            )
        )
        db.commit()

    period = {"start": start.isoformat(), "end": end.isoformat()}
    body = admin.get(KPIS, params=period).json()
    assert body["event_count"] == 24
    assert body["participant_count"] == 2
    result = {kpi["key"]: kpi for kpi in body["kpis"]}
    expected = {
        "misrouting_rate": (0.25, 1, 4),
        "triage_misses": (1.0, 1, 2),
        "service_response_time": (1500.0, None, 4),
        "appointment_conversion": (0.25, 1, 4),
        "resolution_rate": (2 / 3, 2, 3),
        "satisfaction": (4.0, None, 3),
        "top3_hit_rate": (2 / 3, 2, 3),
    }
    assert set(result) == set(expected)
    for key, (value, numerator, sample) in expected.items():
        assert result[key]["value"] == pytest.approx(value), key
        assert result[key]["numerator"] == numerator, key
        assert result[key]["sample_size"] == sample, key

    assert kpis(admin)["satisfaction"]["sample_size"] == 4


def test_invalid_periods_are_rejected(auth_app: FastAPI) -> None:
    admin, _ = create_user(auth_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    moment = "2026-01-05T00:00:00+00:00"
    assert admin.get(KPIS, params={"start": moment, "end": moment}).status_code == 422
    assert admin.get(KPIS, params={"start": "2026-01-05T00:00:00"}).status_code == 422
