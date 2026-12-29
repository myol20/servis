import uuid
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy.orm import Session

from app.core.errors import forbidden, not_found
from app.models import (
    Appointment,
    AuthSession,
    Consent,
    DiagnosticCase,
    Mechanic,
    RoleName,
    ServiceApplication,
    ServiceBranch,
    ServiceCompany,
    User,
    Vehicle,
    VerificationStatus,
)
from app.repositories.resources import ResourceRepository


def ensure_role(user: User, *roles: RoleName) -> User:
    if not user.has_role(*roles):
        raise forbidden()
    return user


def owner_of(resource: object) -> uuid.UUID | None:
    """Return the user who owns ``resource``; unknown types have no owner."""
    match resource:
        case Vehicle() | DiagnosticCase():
            return resource.owner_user_id
        case AuthSession() | Consent() | Mechanic() | Appointment():
            return resource.user_id
        case User():
            return resource.id
        case ServiceCompany():
            return resource.manager_user_id
        case ServiceBranch():
            return resource.company.manager_user_id
        case ServiceApplication():
            return resource.branch.company.manager_user_id
        case _:
            return None


def get_owned_or_404[T](resource: T | None, user: User) -> T:
    """Return ``resource`` only to its owner; others cannot tell whether it exists."""
    if resource is None:
        raise not_found()
    owner_id = owner_of(resource)
    if owner_id is None or owner_id != user.id:
        raise not_found()
    return resource


class CaseAccessView(Protocol):
    """Facts needed to decide mechanic access; built by ``app.services.case_access``."""

    @property
    def owner_user_id(self) -> uuid.UUID: ...

    @property
    def assigned_mechanic_id(self) -> uuid.UUID | None: ...

    @property
    def branch_id(self) -> uuid.UUID | None: ...

    @property
    def share_consent_granted(self) -> bool: ...


@dataclass(frozen=True)
class MechanicScope:
    mechanic_id: uuid.UUID
    verification_status: str
    branch_ids: frozenset[uuid.UUID]


def load_mechanic_scope(db: Session, user: User) -> MechanicScope | None:
    if not user.has_role(RoleName.MECHANIC):
        return None
    repository = ResourceRepository(db)
    mechanic = repository.get_mechanic_for_user(user.id)
    if mechanic is None:
        return None
    return MechanicScope(
        mechanic.id, mechanic.verification_status, repository.mechanic_branch_ids(mechanic.id)
    )


def mechanic_can_access(case: CaseAccessView, scope: MechanicScope) -> bool:
    return (
        scope.verification_status == VerificationStatus.VERIFIED.value
        and case.assigned_mechanic_id == scope.mechanic_id
        and case.share_consent_granted
        and case.branch_id is not None
        and case.branch_id in scope.branch_ids
    )


def get_case_or_404[C: CaseAccessView](
    case: C | None, user: User, mechanic: MechanicScope | None = None
) -> C:
    if case is None:
        raise not_found()
    if case.owner_user_id == user.id:
        return case
    if (
        mechanic is not None
        and user.has_role(RoleName.MECHANIC)
        and mechanic_can_access(case, mechanic)
    ):
        return case
    raise not_found()
