import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.ml.quality import QualityGate
from app.models import Consent, DiagnosticCase, LabelRecord, Mechanic, SuggestionFeedback
from app.repositories.feedback import ML_PURPOSE
from app.triage.rules import default_rules
from tests.feedback_helpers import CONSENT, LABELING, Scenario, grant, label_body, review, scenario
from tests.helpers import audit_entries, create_user, db_session, new_client
from tests.test_mechanic import World
from tests.test_mechanic import world as world
from tests.vehicle_helpers import count


@pytest.fixture
def case(world: World) -> Scenario:
    return scenario(world)


def issues(case: Scenario) -> tuple[str, ...]:
    with db_session(case.world.engine) as db:
        row = db.get(DiagnosticCase, uuid.UUID(case.world.case_id))
        assert row is not None
        return QualityGate(db, default_rules(), allow_synthetic=True).check(row).issues


def test_ml_consent_is_off_by_default_and_can_be_withdrawn(world: World) -> None:
    state = world.owner.get(CONSENT).json()
    assert state["purpose"] == "ml_training_data" and state["granted"] is False
    assert new_client(world.app).get(CONSENT).status_code == 401

    refused = world.owner.post(CONSENT, json={"granted": False, "policy_version": "ml-training-v1"})
    assert refused.status_code == 403
    stale = world.owner.post(CONSENT, json={"granted": True, "policy_version": "old"})
    assert stale.status_code == 409

    assert grant(world.owner).json()["granted"] is True
    assert grant(world.owner).json()["granted"] is True
    assert len(audit_entries(world.engine, "consent.ml_training_granted")) == 1

    assert world.owner.delete(CONSENT).status_code == 204
    assert world.owner.get(CONSENT).json()["granted"] is False
    assert grant(world.owner).json()["granted"] is True
    with db_session(world.engine) as db:
        rows = db.scalars(select(Consent).where(Consent.purpose == ML_PURPOSE)).all()
        assert len(rows) == 2
        assert sum(row.withdrawn_at is None for row in rows) == 1
        db.add(Consent(user_id=world.owner_id, purpose=ML_PURPOSE, policy_version="ml-training-v1"))
        with pytest.raises(IntegrityError):
            db.commit()


def test_suggestion_feedback_is_structured_and_scoped(case: Scenario) -> None:
    suggestion_id = case.suggestion()
    url = f"{case.suggestions_url}/{suggestion_id}/feedback"
    saved = case.world.owner.post(url, json={"verdict": "unsure"})
    assert saved.status_code == 200, saved.text
    assert case.world.owner.post(url, json={"verdict": "accurate"}).json()["my_feedback"] == (
        "accurate"
    )
    assert case.world.owner.post(url, json={"verdict": "x"}).status_code == 422
    assert case.world.owner.post(url, json={"verdict": "accurate", "note": "x"}).status_code == 422

    stranger, _ = create_user(case.world.app, "yabanci@example.com")
    assert stranger.get(case.suggestions_url).status_code == 404
    assert stranger.post(url, json={"verdict": "accurate"}).status_code == 404
    missing = f"{case.suggestions_url}/{uuid.uuid4()}/feedback"
    assert case.world.owner.post(missing, json={"verdict": "accurate"}).status_code == 404

    mechanic_url = f"{case.world.url}/suggestions/{suggestion_id}/feedback"
    assert case.mechanic.post(mechanic_url, json={"verdict": "inaccurate"}).status_code == 200
    outsider, _ = case.world.mechanic("dis@example.com")
    assert outsider.post(mechanic_url, json={"verdict": "accurate"}).status_code == 404

    with db_session(case.world.engine) as db:
        kinds = set(db.scalars(select(SuggestionFeedback.author_kind)))
        assert kinds == {"owner", "mechanic"}
    # Feedback alone never becomes a label.
    assert count(case.world.engine, LabelRecord) == 0
    assert issues(case) == ("no_active_label",)

    case.world.share(case.assignment_id, "symptoms")
    assert case.mechanic.get(f"{case.world.url}/suggestions").status_code == 404


def test_labels_require_consent_and_independent_review(case: Scenario) -> None:
    assert case.mechanic_label().json()["code"] == "ml_consent_required"
    assert case.expert.get(f"{LABELING}/cases").json()["items"] == []
    grant(case.world.owner)

    body = label_body(case.outcome_id, case.fault_id)
    assert case.world.owner.post(f"{case.world.url}/labels", json=body).status_code == 403
    expert_url = f"{LABELING}/cases/{case.world.case_id}/labels"
    assert case.world.owner.post(expert_url, json=body).status_code == 403
    assert (
        case.mechanic.post(
            f"{case.world.url}/labels", json={**body, "label_status": "verified"}
        ).status_code
        == 422
    )

    created = case.mechanic_label()
    assert created.status_code == 201, created.text
    label_id = created.json()["id"]
    assert created.json()["label_status"] == "proposed"
    assert created.json()["labeler_kind"] == "mechanic"
    assert case.mechanic_label().json()["code"] == "label_exists"
    assert "label_not_verified" in issues(case)

    blocked = review(case.expert, label_id)
    assert blocked.json()["code"] == "label_quality_failed"
    assert "missing_customer_confirmation" in blocked.json()["message"]

    case.confirm()
    assert review(case.mechanic, label_id).status_code == 403
    assert review(case.expert, label_id).json()["label_status"] == "verified"
    assert issues(case) == ()

    [item] = case.expert.get(f"{LABELING}/cases").json()["items"]
    assert item["quality_issues"] == []
    assert "sahip@example.com" not in str(item)


def test_expert_cannot_verify_own_label(case: Scenario) -> None:
    grant(case.world.owner)
    case.confirm()
    created = case.team.author.post(
        f"{LABELING}/cases/{case.world.case_id}/labels",
        json=label_body(case.outcome_id, case.fault_id),
    )
    assert created.status_code == 201, created.text
    label_id = created.json()["id"]
    assert review(case.team.author, label_id).json()["code"] == "self_approval"
    assert review(case.expert, label_id).status_code == 200
    assert issues(case) == ()


def test_conflicting_labels_become_disputed(world: World) -> None:
    case = scenario(world, confirmed_fault_id=None)
    label_id = case.verified_label()
    other_fault = case.team.published(title="SENTETİK İkinci")
    second = case.team.author.post(
        f"{LABELING}/cases/{world.case_id}/labels", json=label_body(case.outcome_id, other_fault)
    )
    assert second.json()["label_status"] == "disputed"
    found = issues(case)
    assert "disputed_label" in found and "conflicting_labels" in found
    assert review(case.expert, label_id).json()["code"] == "label_quality_failed"

    assert review(case.expert, second.json()["id"], "reject").json()["label_status"] == "rejected"
    assert review(case.expert, label_id).json()["label_status"] == "verified"
    assert issues(case) == ()


def test_customer_dispute_disputes_label(case: Scenario) -> None:
    grant(case.world.owner)
    assert case.mechanic_label().status_code == 201
    case.confirm("dispute")
    [label] = case.mechanic.get(f"{case.world.url}/labels").json()
    assert label["label_status"] == "disputed"
    assert "customer_disputed_outcome" in issues(case)


def test_quality_gate_checks_consistency_and_eligibility(case: Scenario) -> None:
    case.verified_label()
    with db_session(case.world.engine) as db:
        mechanic = db.scalars(select(Mechanic)).one()
        mechanic.verification_status = "suspended"
        db.commit()
    found = issues(case)
    assert "labeler_not_eligible" in found and "mechanic_not_verified" in found


def test_out_of_scope_fault_is_inconsistent(world: World) -> None:
    case = scenario(world, confirmed_fault_id=None)
    grant(world.owner)
    case.confirm()
    other = case.team.published(
        title="SENTETİK Başka Motor",
        scopes=[{"make_id": case.team.make, "model_id": case.team.model, "engine_code": "SNT-200"}],
    )
    assert case.mechanic_label(other).status_code == 201
    assert "fault_out_of_scope" in issues(case)


def test_database_rejects_unreviewed_verified_label(case: Scenario) -> None:
    grant(case.world.owner)
    case.mechanic_label()
    with db_session(case.world.engine) as db:
        label = db.scalars(select(LabelRecord)).one()
        label.label_status = "verified"
        with pytest.raises(IntegrityError):
            db.commit()
