import uuid
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from typing import Annotated

import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from pydantic import BaseModel
from sqlalchemy import Engine, select
from starlette.routing import BaseRoute

from app.api.deps import DbSession, owned_resource, require_role
from app.core.errors import AppError
from app.models import (
    BranchMechanic,
    Mechanic,
    RoleName,
    ServiceBranch,
    ServiceCompany,
    User,
    Vehicle,
    VehicleMake,
    VehicleModel,
    VehicleVariant,
    VerificationStatus,
)
from app.services.access import get_case_or_404, get_owned_or_404, load_mechanic_scope
from tests.helpers import audit_entries, create_user, db_session, error_of, new_client, register

PUBLIC_ROUTES = {
    "/api/v1/health",
    "/api/v1/auth/register",
    "/api/v1/auth/login",
    "/api/v1/auth/forgot-password",
    "/api/v1/auth/reset-password",
}


class VehiclePatch(BaseModel):
    nickname: str


class BranchPatch(BaseModel):
    name: str


OwnedVehicle = Annotated[
    Vehicle, Depends(owned_resource(Vehicle, "vehicle_id", RoleName.VEHICLE_OWNER))
]
ManagedBranch = Annotated[
    ServiceBranch, Depends(owned_resource(ServiceBranch, "branch_id", RoleName.SERVICE_MANAGER))
]


@dataclass(frozen=True)
class PlaceholderCase:
    id: uuid.UUID
    owner_user_id: uuid.UUID
    assigned_mechanic_id: uuid.UUID | None = None
    branch_id: uuid.UUID | None = None
    share_consent_granted: bool = False


def _resource_router(cases: dict[uuid.UUID, PlaceholderCase]) -> APIRouter:
    """Test-only routes: vehicle, branch and case APIs arrive in later phases."""
    router = APIRouter(prefix="/test")

    @router.get("/vehicles/{vehicle_id}")
    def read_vehicle(vehicle: OwnedVehicle) -> dict[str, str | None]:
        return {"id": str(vehicle.id), "nickname": vehicle.nickname}

    @router.patch("/vehicles/{vehicle_id}")
    def update_vehicle(data: VehiclePatch, vehicle: OwnedVehicle, db: DbSession) -> dict[str, str]:
        vehicle.nickname = data.nickname
        db.commit()
        return {"nickname": data.nickname}

    @router.delete("/vehicles/{vehicle_id}", status_code=204)
    def delete_vehicle(vehicle: OwnedVehicle, db: DbSession) -> None:
        db.delete(vehicle)
        db.commit()

    @router.patch("/branches/{branch_id}")
    def update_branch(data: BranchPatch, branch: ManagedBranch, db: DbSession) -> dict[str, str]:
        branch.name = data.name
        db.commit()
        return {"name": data.name}

    @router.get("/cases/{case_id}")
    def read_case(
        case_id: uuid.UUID,
        db: DbSession,
        user: Annotated[User, Depends(require_role(RoleName.VEHICLE_OWNER, RoleName.MECHANIC))],
    ) -> dict[str, str]:
        case = get_case_or_404(cases.get(case_id), user, load_mechanic_scope(db, user))
        return {"id": str(case.id)}

    return router


@pytest.fixture
def cases() -> dict[uuid.UUID, PlaceholderCase]:
    return {}


@pytest.fixture
def resource_app(auth_app: FastAPI, cases: dict[uuid.UUID, PlaceholderCase]) -> FastAPI:
    auth_app.include_router(_resource_router(cases))
    return auth_app


def _vehicle(engine: Engine, owner_id: uuid.UUID) -> uuid.UUID:
    with db_session(engine) as db:
        make = VehicleMake(name=f"SENTETİK Marka {uuid.uuid4().hex[:6]}")
        db.add(make)
        db.flush()
        model = VehicleModel(make_id=make.id, name="SENTETİK Model 1")
        db.add(model)
        db.flush()
        variant = VehicleVariant(model_id=model.id, model_year=2020, engine_code="SENTETIK")
        db.add(variant)
        db.flush()
        vehicle = Vehicle(owner_user_id=owner_id, variant_id=variant.id, nickname="B aracı")
        db.add(vehicle)
        db.commit()
        return vehicle.id


def _branch(engine: Engine, manager_id: uuid.UUID | None) -> uuid.UUID:
    with db_session(engine) as db:
        company = ServiceCompany(legal_name="SENTETİK Servis", manager_user_id=manager_id)
        branch = ServiceBranch(
            company=company, name="SENTETİK Şube", city="SENTETİK İl", district="SENTETİK İlçe"
        )
        db.add(branch)
        db.commit()
        return branch.id


def _mechanic(
    engine: Engine,
    user_id: uuid.UUID,
    branch_id: uuid.UUID,
    status: VerificationStatus = VerificationStatus.VERIFIED,
) -> uuid.UUID:
    with db_session(engine) as db:
        mechanic = Mechanic(user_id=user_id, verification_status=status.value)
        db.add(mechanic)
        db.flush()
        db.add(BranchMechanic(branch_id=branch_id, mechanic_id=mechanic.id))
        db.commit()
        return mechanic.id


def _roles(engine: Engine, user_id: uuid.UUID) -> frozenset[str]:
    with db_session(engine) as db:
        return db.scalars(select(User).where(User.id == user_id)).one().roles


def test_user_cannot_read_update_or_delete_another_users_vehicle(
    resource_app: FastAPI, engine: Engine
) -> None:
    alice, _ = create_user(resource_app, "a@example.com")
    bob, bob_id = create_user(resource_app, "b@example.com")
    vehicle_id = _vehicle(engine, bob_id)
    url = f"/test/vehicles/{vehicle_id}"
    missing = f"/test/vehicles/{uuid.uuid4()}"

    for method, body in (("GET", None), ("PATCH", {"nickname": "ele geçirildi"}), ("DELETE", None)):
        foreign = alice.request(method, url, json=body)
        absent = alice.request(method, missing, json=body)
        assert foreign.status_code == 404
        assert error_of(foreign) == error_of(absent)

    assert bob.get(url).json()["nickname"] == "B aracı"
    assert bob.patch(url, json={"nickname": "Yeni ad"}).status_code == 200
    assert bob.delete(url).status_code == 204


def test_vehicle_access_requires_authentication(resource_app: FastAPI, engine: Engine) -> None:
    _, owner_id = create_user(resource_app, "a@example.com")
    vehicle_id = _vehicle(engine, owner_id)
    assert new_client(resource_app).get(f"/test/vehicles/{vehicle_id}").status_code == 401


def test_platform_admin_does_not_bypass_vehicle_ownership(
    resource_app: FastAPI, engine: Engine
) -> None:
    admin, _ = create_user(resource_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    _, owner_id = create_user(resource_app, "b@example.com")
    vehicle_id = _vehicle(engine, owner_id)
    assert admin.get(f"/test/vehicles/{vehicle_id}").status_code == 404


def test_mechanic_cannot_access_unassigned_case(
    resource_app: FastAPI, engine: Engine, cases: dict[uuid.UUID, PlaceholderCase]
) -> None:
    owner, owner_id = create_user(resource_app, "sahip@example.com")
    stranger, _ = create_user(resource_app, "yabanci@example.com")
    mechanic, mechanic_user_id = create_user(resource_app, "usta@example.com", RoleName.MECHANIC)
    branch_id = _branch(engine, None)
    mechanic_id = _mechanic(engine, mechanic_user_id, branch_id)

    case = PlaceholderCase(uuid.uuid4(), owner_id, branch_id=branch_id, share_consent_granted=True)
    cases[case.id] = case
    url = f"/test/cases/{case.id}"

    assert owner.get(url).status_code == 200
    assert stranger.get(url).status_code == 404
    assert mechanic.get(url).status_code == 404

    cases[case.id] = replace(case, assigned_mechanic_id=uuid.uuid4())
    assert mechanic.get(url).status_code == 404

    assigned = replace(case, assigned_mechanic_id=mechanic_id)
    cases[case.id] = replace(assigned, share_consent_granted=False)
    assert mechanic.get(url).status_code == 404
    cases[case.id] = replace(assigned, branch_id=uuid.uuid4())
    assert mechanic.get(url).status_code == 404

    cases[case.id] = assigned
    assert mechanic.get(url).status_code == 200


@pytest.mark.parametrize("status", [VerificationStatus.PENDING, VerificationStatus.SUSPENDED])
def test_unverified_mechanic_cannot_access_assigned_case(
    resource_app: FastAPI,
    engine: Engine,
    cases: dict[uuid.UUID, PlaceholderCase],
    status: VerificationStatus,
) -> None:
    mechanic, user_id = create_user(resource_app, "usta@example.com", RoleName.MECHANIC)
    branch_id = _branch(engine, None)
    mechanic_id = _mechanic(engine, user_id, branch_id, status)
    case = PlaceholderCase(uuid.uuid4(), uuid.uuid4(), mechanic_id, branch_id, True)
    cases[case.id] = case
    assert mechanic.get(f"/test/cases/{case.id}").status_code == 404


def test_service_manager_cannot_manage_another_companys_branch(
    resource_app: FastAPI, engine: Engine
) -> None:
    manager, manager_id = create_user(
        resource_app, "yonetici1@example.com", RoleName.SERVICE_MANAGER
    )
    _, other_id = create_user(resource_app, "yonetici2@example.com", RoleName.SERVICE_MANAGER)
    own = _branch(engine, manager_id)
    foreign = _branch(engine, other_id)
    unmanaged = _branch(engine, None)

    for branch_id in (foreign, unmanaged):
        response = manager.patch(f"/test/branches/{branch_id}", json={"name": "Değişti"})
        assert response.status_code == 404
    with db_session(engine) as db:
        branch = db.get(ServiceBranch, foreign)
        assert branch is not None and branch.name == "SENTETİK Şube"

    assert manager.patch(f"/test/branches/{own}", json={"name": "Güncel"}).status_code == 200


def test_branch_management_requires_service_manager_role(
    resource_app: FastAPI, engine: Engine
) -> None:
    user, user_id = create_user(resource_app, "a@example.com")
    branch_id = _branch(engine, user_id)
    response = user.patch(f"/test/branches/{branch_id}", json={"name": "Değişti"})
    assert response.status_code == 403


def test_user_cannot_make_themselves_platform_admin(auth_app: FastAPI, engine: Engine) -> None:
    client, user_id = create_user(auth_app, "a@example.com")
    response = client.post(f"/api/v1/admin/users/{user_id}/roles", json={"role": "platform_admin"})
    assert response.status_code == 403
    assert _roles(engine, user_id) == {"vehicle_owner"}

    smuggled = register(new_client(auth_app), "c@example.com", roles=["platform_admin"])
    assert smuggled.status_code == 422


def test_admin_cannot_change_own_roles(auth_app: FastAPI) -> None:
    admin, admin_id = create_user(auth_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    response = admin.post(f"/api/v1/admin/users/{admin_id}/roles", json={"role": "mechanic"})
    assert response.status_code == 403


def test_role_changes_are_audited_and_apply_immediately(auth_app: FastAPI, engine: Engine) -> None:
    admin, admin_id = create_user(auth_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    user, user_id = create_user(auth_app, "a@example.com")

    granted = admin.post(f"/api/v1/admin/users/{user_id}/roles", json={"role": "mechanic"})
    assert granted.status_code == 200
    assert "mechanic" in user.get("/api/v1/auth/me").json()["roles"]
    entry = audit_entries(engine, "role.granted")[0]
    assert (entry.actor_user_id, entry.entity_id) == (admin_id, user_id)
    assert entry.metadata_json["role"] == "mechanic"
    assert entry.metadata_json["request_id"] == granted.headers["X-Request-ID"]

    revoked = admin.delete(f"/api/v1/admin/users/{user_id}/roles/mechanic")
    assert revoked.status_code == 200
    assert user.get("/api/v1/auth/me").json()["roles"] == ["vehicle_owner"]
    assert len(audit_entries(engine, "role.revoked")) == 1


def test_critical_admin_action_is_written_to_audit_logs(auth_app: FastAPI, engine: Engine) -> None:
    admin, admin_id = create_user(auth_app, "admin@example.com", RoleName.PLATFORM_ADMIN)
    user, user_id = create_user(auth_app, "a@example.com")

    response = admin.patch(f"/api/v1/admin/users/{user_id}/status", json={"status": "suspended"})
    assert response.status_code == 200
    [entry] = audit_entries(engine, "admin.user_status_changed")
    assert entry.actor_user_id == admin_id
    assert entry.entity_type == "user"
    assert entry.entity_id == user_id
    assert entry.metadata_json["previous"] == "active"
    assert entry.metadata_json["current"] == "suspended"
    assert user.get("/api/v1/auth/me").status_code == 401


def test_get_owned_or_404_denies_unknown_resource_types() -> None:
    user = User(id=uuid.uuid4(), name="x", email="x@example.com", password_hash="x")
    with pytest.raises(AppError) as caught:
        get_owned_or_404(object(), user)
    assert caught.value.status_code == 404


def _walk(dependant: Dependant) -> Iterator[Dependant]:
    for child in dependant.dependencies:
        yield child
        yield from _walk(child)


def _api_routes(routes: Sequence[BaseRoute]) -> Iterator[APIRoute]:
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        elif (included := getattr(route, "original_router", None)) is not None:
            yield from _api_routes(included.routes)


def test_every_non_public_endpoint_uses_require_role(app: FastAPI) -> None:
    routes = list(_api_routes(app.routes))
    operations = sum(len(methods) for methods in app.openapi()["paths"].values())
    assert sum(len(route.methods or ()) for route in routes) == operations
    for route in routes:
        path = f"/api/v1{route.path}"
        if path in PUBLIC_ROUTES:
            continue
        assert any(hasattr(dep.call, "required_roles") for dep in _walk(route.dependant)), path
