import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models import (
    Appointment,
    AuthSession,
    CaseAssignment,
    CaseMessage,
    Consent,
    DiagnosticCase,
    Mechanic,
    MechanicDocument,
    RepairOutcome,
    RoleName,
    ServiceBranch,
    ServiceCompany,
    User,
    Vehicle,
)
from tests.case_helpers import upload
from tests.feedback_helpers import scenario
from tests.helpers import PASSWORD, audit_entries, create_user, db_session, login, new_client
from tests.test_mechanic import World, _document
from tests.test_mechanic import world as world
from tests.vehicle_helpers import API, count

EXPORT = f"{API}/privacy/export"
DELETE = f"{API}/privacy/account-deletion"


def delete_account(client: TestClient, password: str = PASSWORD) -> Any:
    return client.post(DELETE, json={"password": password, "confirmation": "HESABIMI SIL"})


def test_export_contains_only_own_data(world: World) -> None:
    case = scenario(world)
    case.verified_label()
    world.owner.post(f"{world.owned(case.assignment_id)}/messages", json={"body": "Merhaba"})
    response = world.owner.get(EXPORT)
    assert response.status_code == 200, response.text
    assert response.headers["Content-Disposition"].startswith("attachment")
    body = response.json()
    assert body["account"]["email"] == "sahip@example.com"
    assert body["vehicles"][0]["plate_masked"].endswith("1234")
    assert "00ZZ1234" not in response.text
    assert body["diagnostic_cases"][0]["id"] == world.case_id
    assert body["appointments"][0]["id"] == world.appointment_id
    assert body["repair_outcomes"] and body["consents"] and body["audit_events"]
    for secret in ("password_hash", "token_hash", "storage_key", "usta@example.com"):
        assert secret not in response.text
    assert len(audit_entries(world.engine, "privacy.data_exported")) == 1

    stranger, _ = create_user(world.app, "yabanci@example.com")
    other = stranger.get(EXPORT).json()
    assert other["vehicles"] == [] and other["diagnostic_cases"] == []
    assert new_client(world.app).get(EXPORT).status_code == 401


def test_mechanic_export_includes_profile(world: World) -> None:
    mechanic, _ = world.working()
    body = mechanic.get(EXPORT).json()
    assert len(body["mechanic_profile"]) == 1
    assert body["mechanic_assignments"][0]["case_id"] == world.case_id
    assert body["diagnostic_cases"] == []


def test_export_is_rate_limited(auth_app: FastAPI) -> None:
    client, _ = create_user(auth_app, "sahip@example.com")
    for _ in range(auth_app.state.settings.privacy_exports_max_per_user):
        assert client.get(EXPORT).status_code == 200
    assert client.get(EXPORT).status_code == 429


def test_deletion_requires_password_and_confirmation(auth_app: FastAPI) -> None:
    client, _ = create_user(auth_app, "sahip@example.com")
    assert delete_account(client, "yanlis-parola").status_code == 400
    missing = client.post(DELETE, json={"password": PASSWORD, "confirmation": "evet"})
    assert missing.status_code == 422
    assert client.get(f"{API}/auth/me").status_code == 200


def test_owner_account_deletion_erases_personal_data(world: World) -> None:
    assert upload(world.owner, world.case_id).status_code == 201
    case = scenario(world)
    case.verified_label()
    storage = Path(world.app.state.settings.attachment_storage_dir)
    assert any(p.is_file() for p in storage.rglob("*"))

    response = delete_account(world.owner)
    assert response.status_code == 204, response.text
    assert world.owner.get(f"{API}/auth/me").status_code == 401
    assert login(new_client(world.app), "sahip@example.com").status_code == 401

    for model in (Vehicle, DiagnosticCase, Appointment, Consent, CaseAssignment, RepairOutcome):
        assert count(world.engine, model) == 0, model.__name__
    assert not any(p.is_file() for p in storage.rglob("*"))
    with db_session(world.engine) as db:
        user = db.get(User, world.owner_id)
        assert user is not None
        assert user.deleted_at is not None and user.phone is None and not user.roles
        assert user.email.endswith("@deleted.invalid")
        assert db.scalars(select(AuthSession).where(AuthSession.user_id == user.id)).all() == []
    assert len(audit_entries(world.engine, "privacy.account_deleted")) == 1

    revive = world.admin.patch(
        f"{API}/admin/users/{world.owner_id}/status", json={"status": "active"}
    )
    assert revive.status_code == 404


def test_mechanic_deletion_keeps_customer_history(world: World) -> None:
    case = scenario(world)
    case.verified_label()
    with db_session(world.engine) as db:
        mechanic = db.scalars(select(Mechanic)).one()
        mechanic_id = mechanic.id
    assert delete_account(case.mechanic).status_code == 204
    with db_session(world.engine) as db:
        row = db.get(Mechanic, mechanic_id)
        assert row is not None and row.verification_status == "suspended"
        assert row.credentials_summary is None
    assert count(world.engine, RepairOutcome) == 1
    assert world.owner.get(f"{API}/diagnostic-cases/{world.case_id}").status_code == 200


def test_mechanic_deletion_cancels_open_work_and_documents(world: World) -> None:
    mechanic, assignment_id = world.working()
    assert mechanic.post(f"{world.url}/messages", json={"body": "Kişisel not"}).status_code == 201
    assert delete_account(mechanic).status_code == 204
    with db_session(world.engine) as db:
        assignment = db.get(CaseAssignment, uuid.UUID(assignment_id))
        assert assignment is not None and assignment.status == "cancelled"
        assert "Kişisel not" not in db.scalars(select(CaseMessage.body)).one()

    pending, _ = world.mechanic("aday@example.com", status="pending")
    assert _document(pending).status_code == 201
    assert delete_account(pending).status_code == 204
    assert count(world.engine, MechanicDocument) == 0


def test_manager_deletion_suspends_company(world: World) -> None:
    assert delete_account(world.manager).status_code == 204
    with db_session(world.engine) as db:
        branch = db.get(ServiceBranch, world.branch)
        assert branch is not None and branch.active is False
        company = db.get(ServiceCompany, branch.company_id)
        assert company is not None and company.manager_user_id is None


def test_admin_can_delete_own_account(auth_app: FastAPI) -> None:
    admin, _ = create_user(auth_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    assert delete_account(admin).status_code == 204
