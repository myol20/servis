import uuid
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError

from app.fixtures.seed_services import seed_synthetic_services
from app.models import (
    BranchMechanic,
    CaseAssignment,
    CaseMessage,
    Consent,
    Mechanic,
    RepairOutcome,
    RoleName,
    ServiceBranch,
    User,
)
from app.services.case_handover import SHARE_POLICY_VERSION
from tests.case_helpers import CASES, PNG, create_case, upload
from tests.helpers import audit_entries, create_user, db_session, error_of, new_client
from tests.knowledge_helpers import Editors
from tests.test_services import (
    APPOINTMENTS,
    MANAGE,
    PDF,
    approved,
    assign_manager,
    branch_id,
    next_weekday,
)
from tests.vehicle_helpers import API, count, create_vehicle, make_id, model_id, seed, variants

MECHANIC = f"{API}/mechanic"
PHONE = "0000 111 22 33"
DESCRIPTION = "Sentetik klima arızası"
ALL_SCOPES = ["symptoms", "attachments", "vehicle", "contact"]
OUTCOME = {
    "diagnosis_summary": "SENTETİK teşhis",
    "work_summary": "SENTETİK iş özeti",
    "parts": [{"name": "SENTETİK parça", "quantity": 2}],
    "resolved": True,
}


@dataclass
class World:
    app: FastAPI
    engine: Engine
    owner: TestClient
    owner_id: uuid.UUID
    manager: TestClient
    admin: TestClient
    branch: uuid.UUID
    case_id: str
    appointment_id: str

    def mechanic(
        self, email: str = "usta@example.com", status: str = "verified", branch: Any = None
    ) -> tuple[TestClient, uuid.UUID]:
        client, user_id = create_user(self.app, email, RoleName.MECHANIC)
        with db_session(self.engine) as db:
            row = Mechanic(user_id=user_id, verification_status=status, specialties=["climate"])
            db.add(row)
            db.flush()
            db.add(BranchMechanic(branch_id=branch or self.branch, mechanic_id=row.id))
            db.commit()
            return client, row.id

    def assign(self, mechanic_id: uuid.UUID, appointment_id: str | None = None) -> Any:
        target = appointment_id or self.appointment_id
        return self.manager.post(
            f"{MANAGE}/branches/{self.branch}/appointments/{target}/assignments",
            json={"mechanic_id": str(mechanic_id)},
        )

    def assigned(self, mechanic_id: uuid.UUID) -> str:
        response = self.assign(mechanic_id)
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def owned(self, assignment_id: str) -> str:
        return f"{CASES}/{self.case_id}/assignments/{assignment_id}"

    def share(self, assignment_id: str, *scopes: str) -> Any:
        return self.owner.post(
            f"{self.owned(assignment_id)}/shares",
            json={"scopes": list(scopes), "policy_version": SHARE_POLICY_VERSION},
        )

    @property
    def url(self) -> str:
        return f"{MECHANIC}/cases/{self.case_id}"

    def inbox(self, client: TestClient) -> list[dict[str, Any]]:
        response = client.get(f"{MECHANIC}/cases")
        assert response.status_code == 200, response.text
        items: list[dict[str, Any]] = response.json()["items"]
        return items

    def working(self) -> tuple[TestClient, str]:
        client, mechanic_id = self.mechanic()
        assignment_id = self.assigned(mechanic_id)
        assert self.share(assignment_id, *ALL_SCOPES).status_code == 200
        assert client.patch(self.url, json={"action": "accept"}).status_code == 200
        return client, assignment_id

    def set_status(self, mechanic_id: uuid.UUID, status: str) -> None:
        with db_session(self.engine) as db:
            row = db.get(Mechanic, mechanic_id)
            assert row is not None
            row.verification_status = status
            db.commit()


@pytest.fixture
def world(auth_app: FastAPI, engine: Engine) -> World:
    with db_session(engine) as db:
        seed_synthetic_services(db, auth_app.state.settings)
    seed(auth_app)
    owner, owner_id = create_user(auth_app, "sahip@example.com")
    with db_session(engine) as db:
        user = db.get(User, owner_id)
        assert user is not None
        user.phone = PHONE
        db.commit()
    manager, manager_id = create_user(auth_app, "yonetici@example.com", RoleName.SERVICE_MANAGER)
    assign_manager(engine, "A", manager_id)
    admin, _ = create_user(auth_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    vehicle = create_vehicle(owner, mileage_km=50000, plate="00ZZ1234")
    case = create_case(owner, vehicle["id"], description=DESCRIPTION)
    branch = branch_id(engine, "A1")
    draft = {
        "case_id": case["id"],
        "branch_id": str(branch),
        "requested_at": next_weekday(),
        "share_fields": ["vehicle", "symptoms", "description", "phone"],
    }
    booked = owner.post(APPOINTMENTS, json=approved(owner, draft))
    assert booked.status_code == 201, booked.text
    return World(
        auth_app, engine, owner, owner_id, manager, admin, branch, case["id"], booked.json()["id"]
    )


def assert_hidden(world: World, client: TestClient) -> None:
    missing = client.get(f"{MECHANIC}/cases/{uuid.uuid4()}")
    response = client.get(world.url)
    assert response.status_code == 404
    assert error_of(response) == error_of(missing)
    assert PHONE not in response.text and DESCRIPTION not in response.text
    assert client.get(f"{world.url}/messages").status_code == 404
    assert client.post(f"{world.url}/messages", json={"body": "Merhaba"}).status_code == 404
    assert client.patch(world.url, json={"action": "accept"}).status_code == 404
    assert client.post(f"{world.url}/repair-outcome", json=OUTCOME).status_code == 404
    assert world.inbox(client) == []


# Access policy


def test_unassigned_mechanic_gets_404(world: World) -> None:
    first, first_id = world.mechanic("usta1@example.com")
    second, _ = world.mechanic("usta2@example.com")
    assert_hidden(world, first)

    assignment_id = world.assigned(first_id)
    assert world.share(assignment_id, *ALL_SCOPES).status_code == 200
    assert first.get(world.url).status_code == 200
    assert_hidden(world, second)


def test_other_branch_case_is_404(world: World) -> None:
    other_branch = branch_id(world.engine, "A2")
    outsider, outsider_id = world.mechanic("diger@example.com", branch=other_branch)
    assert world.assign(outsider_id).status_code == 404

    member, member_id = world.mechanic()
    assignment_id = world.assigned(member_id)
    assert world.share(assignment_id, *ALL_SCOPES).status_code == 200
    assert_hidden(world, outsider)

    # An assignment pointing at a branch the mechanic does not belong to stays hidden.
    with db_session(world.engine) as db:
        row = db.get(CaseAssignment, uuid.UUID(assignment_id))
        assert row is not None
        row.branch_id = other_branch
        db.commit()
    assert_hidden(world, member)


def test_removing_branch_membership_closes_access(world: World) -> None:
    client, mechanic_id = world.mechanic()
    assignment_id = world.assigned(mechanic_id)
    world.share(assignment_id, "symptoms")
    assert client.get(world.url).status_code == 200
    response = world.manager.delete(f"{MANAGE}/branches/{world.branch}/mechanics/{mechanic_id}")
    assert response.status_code == 204
    assert_hidden(world, client)


@pytest.mark.parametrize("status", ["pending", "suspended"])
def test_unverified_mechanic_cannot_receive_or_see_cases(world: World, status: str) -> None:
    client, mechanic_id = world.mechanic(status=status)
    response = world.assign(mechanic_id)
    assert response.status_code == 409
    assert response.json()["code"] == "mechanic_not_verified"
    assert count(world.engine, CaseAssignment) == 0

    world.set_status(mechanic_id, "verified")
    assignment_id = world.assigned(mechanic_id)
    world.share(assignment_id, *ALL_SCOPES)
    assert client.get(world.url).status_code == 200

    world.set_status(mechanic_id, status)
    assert_hidden(world, client)


def test_suspended_branch_closes_access(world: World) -> None:
    client, _ = world.working()
    with db_session(world.engine) as db:
        branch = db.get(ServiceBranch, world.branch)
        assert branch is not None
        branch.verification_status = "suspended"
        db.commit()
    assert_hidden(world, client)


def test_mechanic_endpoints_require_role(world: World) -> None:
    assert new_client(world.app).get(f"{MECHANIC}/cases").status_code == 401
    assert world.owner.get(f"{MECHANIC}/cases").status_code == 403
    assert world.admin.get(world.url).status_code == 403


# Sharing consent


def test_without_share_consent_nothing_is_visible(world: World) -> None:
    client, mechanic_id = world.mechanic()
    world.assigned(mechanic_id)
    assert_hidden(world, client)


def test_only_granted_scopes_are_shared(world: World) -> None:
    client, mechanic_id = world.mechanic()
    assignment_id = world.assigned(mechanic_id)
    assert world.share(assignment_id, "vehicle").status_code == 200

    response = client.get(world.url)
    assert response.headers["Cache-Control"] == "private, no-store"
    body = response.json()
    assert body["shared_scopes"] == ["vehicle"]
    assert body["vehicle"]["mileage_km"] == 50000
    assert body["symptoms"] is None and body["attachments"] is None and body["contact"] is None
    assert body["severity"] is None
    assert PHONE not in response.text and DESCRIPTION not in response.text
    assert "1234" not in str(body["vehicle"])

    world.share(assignment_id, "vehicle", "symptoms", "contact")
    body = client.get(world.url).json()
    assert body["contact"]["phone"] == PHONE
    assert body["symptoms"]["description"] == DESCRIPTION

    world.share(assignment_id, "symptoms")
    response = client.get(world.url)
    assert response.json()["contact"] is None and response.json()["vehicle"] is None
    assert PHONE not in response.text


def test_withdrawing_consent_closes_access_immediately(world: World) -> None:
    client, assignment_id = world.working()
    assert client.get(world.url).json()["contact"]["phone"] == PHONE

    withdrawn = world.share(assignment_id)
    assert withdrawn.status_code == 200
    assert not any(share["granted"] for share in withdrawn.json()["shares"])
    assert_hidden(world, client)

    with db_session(world.engine) as db:
        rows = db.scalars(select(Consent).where(Consent.purpose.like("case_share.%"))).all()
        assert len(rows) == 4 and all(row.withdrawn_at is not None for row in rows)
    assert len(audit_entries(world.engine, "case.share_changed")) == 2

    world.share(assignment_id, "symptoms")
    assert client.get(world.url).status_code == 200


def test_only_owner_manages_shares(world: World) -> None:
    client, mechanic_id = world.mechanic()
    assignment_id = world.assigned(mechanic_id)
    stranger, _ = create_user(world.app, "yabanci@example.com")
    body = {"scopes": ["contact"], "policy_version": SHARE_POLICY_VERSION}
    for other in (client, stranger, world.manager):
        assert other.post(f"{world.owned(assignment_id)}/shares", json=body).status_code == 404
        assert other.get(f"{CASES}/{world.case_id}/assignments").status_code == 404
    stale = world.owner.post(
        f"{world.owned(assignment_id)}/shares", json={"scopes": [], "policy_version": "old"}
    )
    assert stale.status_code == 409
    assert world.share(assignment_id, "vin").status_code == 422


def test_attachments_need_both_consents(world: World) -> None:
    granted = upload(world.owner, world.case_id).json()["id"]
    pending = upload(world.owner, world.case_id, consent=False).json()["id"]
    client, mechanic_id = world.mechanic()
    assignment_id = world.assigned(mechanic_id)
    world.share(assignment_id, "symptoms")
    link = f"{world.url}/attachments/{granted}/download-url"
    assert client.post(link).status_code == 404

    world.share(assignment_id, "symptoms", "attachments")
    assert [a["id"] for a in client.get(world.url).json()["attachments"]] == [granted]
    assert client.post(f"{world.url}/attachments/{pending}/download-url").status_code == 404
    signed = f"{API}{client.post(link).json()['url']}"
    assert client.get(signed).content == PNG

    world.share(assignment_id, "symptoms")
    assert client.get(signed).status_code == 404


def test_cancelling_appointment_closes_access(world: World) -> None:
    client, assignment_id = world.working()
    assert world.owner.post(f"{APPOINTMENTS}/{world.appointment_id}/cancel").status_code == 200
    assert_hidden(world, client)
    [view] = world.owner.get(f"{CASES}/{world.case_id}/assignments").json()
    assert view["id"] == assignment_id
    assert view["status"] == "cancelled" and view["active"] is False


# Assignment flow


def test_assignment_lifecycle(world: World) -> None:
    client, mechanic_id = world.mechanic()
    _, other_id = world.mechanic("usta2@example.com")
    assignment_id = world.assigned(mechanic_id)
    assert world.assign(other_id).json()["code"] == "assignment_exists"

    world.share(assignment_id, "symptoms")
    assert world.inbox(client)[0]["status"] == "offered"
    assert client.post(f"{world.url}/messages", json={"body": "x"}).status_code == 409
    assert client.patch(world.url, json={"action": "start"}).status_code == 409
    assert client.patch(world.url, json={"action": "accept"}).json()["status"] == "accepted"
    assert client.patch(world.url, json={"action": "start"}).json()["status"] == "in_progress"

    confirmed = client.patch(f"{world.url}/appointment", json={"decision": "confirm"})
    assert confirmed.json()["appointment"]["status"] == "confirmed"

    metrics = client.get(f"{MECHANIC}/profile").json()["metrics"]
    assert metrics["assigned"] == 1 and metrics["responded"] == 1
    assert metrics["average_response_minutes"] is not None

    cancelled = world.manager.post(
        f"{MANAGE}/branches/{world.branch}/assignments/{assignment_id}/cancel"
    )
    assert cancelled.json()["status"] == "cancelled"
    assert_hidden(world, client)


def test_declined_assignment_can_be_reassigned_without_old_consent(world: World) -> None:
    first, first_id = world.mechanic("usta1@example.com")
    second, second_id = world.mechanic("usta2@example.com")
    assignment_id = world.assigned(first_id)
    world.share(assignment_id, "contact")
    declined = first.patch(world.url, json={"action": "decline"})
    assert declined.status_code == 200 and declined.json() is None
    assert_hidden(world, first)

    world.assigned(second_id)
    assert_hidden(world, second)


def test_foreign_manager_cannot_assign(world: World) -> None:
    _, mechanic_id = world.mechanic()
    foreign, _ = create_user(world.app, "baska@example.com", RoleName.SERVICE_MANAGER)
    response = foreign.post(
        f"{MANAGE}/branches/{world.branch}/appointments/{world.appointment_id}/assignments",
        json={"mechanic_id": str(mechanic_id)},
    )
    assert response.status_code == 404


# Messages


def test_messages_are_escaped_and_scoped(world: World) -> None:
    client, assignment_id = world.working()
    payload = "<script>alert(\"x\")</script> & 'y'"
    sent = client.post(f"{world.url}/messages", json={"body": payload, "kind": "question"})
    assert sent.status_code == 201, sent.text
    body = sent.json()["body"]
    assert "<" not in body and ">" not in body and '"' not in body
    assert body.startswith("&lt;script&gt;")
    with db_session(world.engine) as db:
        assert db.scalars(select(CaseMessage.body)).one() == body

    owner_url = f"{world.owned(assignment_id)}/messages"
    reply = world.owner.post(owner_url, json={"body": "Evet"})
    assert reply.status_code == 201
    assert world.owner.post(owner_url, json={"body": "x", "kind": "offer"}).status_code == 422
    items = world.owner.get(owner_url).json()["items"]
    assert [(m["sender"], m["mine"], m["kind"]) for m in items] == [
        ("mechanic", False, "question"),
        ("owner", True, "message"),
    ]
    stranger, _ = create_user(world.app, "yabanci@example.com")
    assert stranger.get(owner_url).status_code == 404
    assert client.post(f"{world.url}/messages", json={"body": "  "}).status_code == 422
    assert client.post(f"{world.url}/messages", json={"body": "a\x00b"}).status_code == 422


def test_messages_are_rate_limited(world: World) -> None:
    client, assignment_id = world.working()
    world.app.state.settings.case_messages_max_per_assignment = 2
    for _ in range(2):
        assert client.post(f"{world.url}/messages", json={"body": "x"}).status_code == 201
    limited = client.post(f"{world.url}/messages", json={"body": "x"})
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers
    owner_url = f"{world.owned(assignment_id)}/messages"
    assert world.owner.post(owner_url, json={"body": "y"}).status_code == 201


# Repair outcome


def test_outcome_is_unconfirmed_until_owner_confirms(world: World) -> None:
    client, assignment_id = world.working()
    smuggled = client.post(
        f"{world.url}/repair-outcome", json={**OUTCOME, "customer_confirmed": True}
    )
    assert smuggled.status_code == 422

    created = client.post(f"{world.url}/repair-outcome", json=OUTCOME)
    assert created.status_code == 201, created.text
    assert created.json()["customer_confirmed"] is False
    assert created.json()["customer_confirmed_at"] is None
    assert client.get(world.url).json()["status"] == "completed"
    assert client.post(f"{world.url}/repair-outcome", json=OUTCOME).status_code == 409

    decision = f"{world.owned(assignment_id)}/repair-outcome/decision"
    stranger, _ = create_user(world.app, "yabanci@example.com")
    for other in (client, stranger, world.manager, world.admin):
        assert other.post(decision, json={"decision": "confirm"}).status_code == 404
    with db_session(world.engine) as db:
        assert db.scalars(select(RepairOutcome.customer_confirmed)).one() is False

    confirmed = world.owner.post(decision, json={"decision": "confirm"})
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["outcome"]["customer_confirmed"] is True
    assert world.owner.get(f"{CASES}/{world.case_id}").json()["status"] == "closed"
    assert world.owner.post(decision, json={"decision": "dispute"}).status_code == 409
    assert len(audit_entries(world.engine, "case.repair_outcome_decided")) == 1


def test_disputed_outcome_stays_unconfirmed(world: World) -> None:
    client, assignment_id = world.working()
    client.post(f"{world.url}/repair-outcome", json=OUTCOME)
    response = world.owner.post(
        f"{world.owned(assignment_id)}/repair-outcome/decision", json={"decision": "dispute"}
    )
    outcome = response.json()["outcome"]
    assert outcome["customer_confirmed"] is False and outcome["customer_disputed_at"]
    assert world.owner.get(f"{CASES}/{world.case_id}").json()["status"] == "open"


def test_outcome_accepts_only_published_faults(world: World) -> None:
    client, _ = world.working()
    author, author_id = create_user(world.app, "yazar@example.com", RoleName.TECHNICAL_EDITOR)
    reviewer, reviewer_id = create_user(
        world.app, "inceleyen@example.com", RoleName.TECHNICAL_EDITOR
    )
    make = make_id(author)
    model = model_id(author, make)
    variant = next(v for v in variants(author, model, 2020) if v["engine_code"] == "SNT-100")
    team = Editors(world.app, author, author_id, reviewer, reviewer_id, make, model, variant)
    draft = team.create(title="SENTETİK Taslak")
    published = team.published()
    options = client.get(f"{world.url}/fault-options").json()
    assert [o["fault_id"] for o in options] == [published]
    rejected = client.post(
        f"{world.url}/repair-outcome", json={**OUTCOME, "confirmed_fault_id": draft}
    )
    assert rejected.json()["code"] == "unknown_fault"
    created = client.post(
        f"{world.url}/repair-outcome", json={**OUTCOME, "confirmed_fault_id": published}
    )
    assert created.status_code == 201, created.text
    assert created.json()["confirmed_fault_title"] == "SENTETİK Test Kaydı"


def test_database_rejects_inconsistent_confirmation(world: World) -> None:
    client, _ = world.working()
    client.post(f"{world.url}/repair-outcome", json=OUTCOME)
    with db_session(world.engine) as db:
        row = db.scalars(select(RepairOutcome)).one()
        row.customer_confirmed = True
        with pytest.raises(IntegrityError):
            db.commit()


# Mechanic verification


def _document(client: TestClient, content: bytes = PDF) -> Any:
    return client.post(
        f"{MECHANIC}/documents",
        params={"document_type": "qualification"},
        content=content,
        headers={"Content-Type": "application/pdf", "X-File-Extension": "pdf"},
    )


def test_mechanic_verification_flow(world: World) -> None:
    client, _ = create_user(world.app, "yeni@example.com", RoleName.MECHANIC)
    assert client.get(f"{MECHANIC}/profile").status_code == 404
    profile = {"credentials_summary": "SENTETİK deneyim", "specialties": ["engine"]}
    created = client.post(f"{MECHANIC}/profile", json=profile)
    assert created.status_code == 200, created.text
    mechanic_id = created.json()["id"]
    assert created.json()["verification_status"] == "pending"
    forged = client.post(f"{MECHANIC}/profile", json={**profile, "verification_status": "verified"})
    assert forged.status_code == 422

    review = f"{API}/admin/mechanics/{mechanic_id}"
    assert client.patch(review, json={"action": "verify"}).status_code == 403
    assert world.admin.patch(review, json={"action": "verify"}).json()["code"] == (
        "document_required"
    )
    assert _document(client, b"not a pdf").status_code == 415
    document = _document(client)
    assert document.status_code == 201, document.text
    assert "storage_key" not in document.json()

    content = f"{API}/mechanics/{mechanic_id}/documents/{document.json()['id']}/content"
    other, _ = world.mechanic("diger@example.com")
    assert other.get(content).status_code == 404
    assert world.manager.get(content).status_code == 403
    assert client.get(content).content == PDF
    assert world.admin.get(content).content == PDF

    queue = world.admin.get(f"{API}/admin/mechanics", params={"status": "pending"}).json()
    assert [m["id"] for m in queue["items"]] == [mechanic_id]
    verified = world.admin.patch(review, json={"action": "verify"})
    assert verified.json()["verification_status"] == "verified"

    members = f"{MANAGE}/branches/{world.branch}/mechanics"
    assert world.manager.post(members, json={"email": "sahip@example.com"}).status_code == 404
    linked = world.manager.post(members, json={"email": "yeni@example.com"})
    assert linked.status_code == 201 and linked.json()["assignable"] is True

    changed = client.post(f"{MECHANIC}/profile", json={**profile, "specialties": ["brakes"]})
    assert changed.json()["verification_status"] == "pending"

    assert world.admin.patch(review, json={"action": "suspend"}).status_code == 422
    suspended = world.admin.patch(review, json={"action": "suspend", "review_note": "SENTETİK"})
    assert suspended.json()["verification_status"] == "suspended"
    assert client.post(f"{MECHANIC}/profile", json=profile).status_code == 403


def test_admin_cannot_verify_own_mechanic_profile(world: World) -> None:
    client, user_id = create_user(
        world.app, "ikisi@example.com", RoleName.MECHANIC, RoleName.PLATFORM_ADMIN
    )
    with db_session(world.engine) as db:
        row = Mechanic(user_id=user_id, specialties=["engine"])
        db.add(row)
        db.commit()
        mechanic_id = row.id
    response = client.patch(f"{API}/admin/mechanics/{mechanic_id}", json={"action": "verify"})
    assert response.status_code == 403 and response.json()["code"] == "self_approval"
