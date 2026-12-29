"""Single authorization point for a mechanic's access to a case."""

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.errors import not_found
from app.models import (
    Appointment,
    CaseAssignment,
    DiagnosticCase,
    Mechanic,
    RoleName,
    ServiceBranch,
    User,
    UserStatus,
    VerificationStatus,
)
from app.models.enums import ShareScope
from app.repositories.diagnostic import DiagnosticRepository
from app.repositories.mechanic import VISIBLE_ASSIGNMENTS, MechanicRepository
from app.repositories.resources import ResourceRepository
from app.repositories.service import ACTIVE_APPOINTMENTS, ServiceRepository
from app.services.access import MechanicScope, load_mechanic_scope, mechanic_can_access
from app.services.appointments import SHARE_PURPOSE


@dataclass(frozen=True)
class _Facts:
    owner_user_id: uuid.UUID
    assigned_mechanic_id: uuid.UUID | None
    branch_id: uuid.UUID | None
    share_consent_granted: bool


@dataclass(frozen=True)
class CaseAccess:
    case: DiagnosticCase
    assignment: CaseAssignment
    branch: ServiceBranch
    appointment: Appointment
    scopes: frozenset[ShareScope]

    def allows(self, scope: ShareScope) -> bool:
        return scope in self.scopes


class CaseAccessPolicy:
    """Evaluates access from current database state on every call."""

    def __init__(self, db: Session, *, allow_synthetic: bool) -> None:
        self._db = db
        self._repo = MechanicRepository(db)
        self._cases = DiagnosticRepository(db)
        self._services = ServiceRepository(db, allow_synthetic=allow_synthetic)
        self._resources = ResourceRepository(db)

    def eligible(self, mechanic: Mechanic, branch_id: uuid.UUID) -> bool:
        """Whether ``mechanic`` may receive or hold a case of ``branch_id``."""
        user = self._repo.user(mechanic.user_id)
        return (
            user is not None
            and user.status == UserStatus.ACTIVE.value
            and user.has_role(RoleName.MECHANIC)
            and mechanic.verification_status == VerificationStatus.VERIFIED.value
            and branch_id in self._resources.mechanic_branch_ids(mechanic.id)
            and self._services.listed_branch(branch_id) is not None
        )

    def appointment_active(self, appointment: Appointment) -> bool:
        consent = self._services.consent(appointment.consent_id)
        return (
            appointment.status in ACTIVE_APPOINTMENTS
            and consent is not None
            and consent.withdrawn_at is None
            and consent.user_id == appointment.user_id
            and consent.purpose == SHARE_PURPOSE
        )

    def assignment_live(self, assignment: CaseAssignment) -> bool:
        appointment = self._services.appointment(assignment.appointment_id)
        return (
            assignment.status in VISIBLE_ASSIGNMENTS
            and appointment is not None
            and appointment.case_id == assignment.case_id
            and appointment.branch_id == assignment.branch_id
            and self.appointment_active(appointment)
        )

    def scopes(self, assignment: CaseAssignment, owner_id: uuid.UUID) -> frozenset[ShareScope]:
        return frozenset(
            ShareScope(share.scope)
            for share, _ in self._repo.active_shares(assignment.id, owner_id)
            if share.case_id == assignment.case_id
        )

    def _evaluate(
        self, user: User, scope: MechanicScope, case: DiagnosticCase, assignment: CaseAssignment
    ) -> CaseAccess | None:
        if case.owner_user_id == user.id or assignment.case_id != case.id:
            return None
        if not self.assignment_live(assignment):
            return None
        scopes = self.scopes(assignment, case.owner_user_id)
        facts = _Facts(
            case.owner_user_id, assignment.mechanic_id, assignment.branch_id, bool(scopes)
        )
        if not mechanic_can_access(facts, scope):
            return None
        branch = self._services.listed_branch(assignment.branch_id)
        appointment = self._services.appointment(assignment.appointment_id)
        if branch is None or appointment is None:
            return None
        return CaseAccess(case, assignment, branch, appointment, scopes)

    def _scope(self, user: User) -> MechanicScope | None:
        if user.status != UserStatus.ACTIVE.value:
            return None
        return load_mechanic_scope(self._db, user)

    def case_access(
        self, user: User, case_id: uuid.UUID, *, lock: bool = False, scope: ShareScope | None = None
    ) -> CaseAccess:
        """Return the mechanic's access to ``case_id`` or raise 404."""
        mechanic = self._scope(user)
        if mechanic is None or mechanic.verification_status != VerificationStatus.VERIFIED.value:
            raise not_found()
        assignment = self._repo.visible_assignment(case_id, mechanic.mechanic_id)
        if assignment is None:
            raise not_found()
        if lock:
            case = self._cases.lock(case_id)
            # Re-read everything that may have changed while waiting for the lock.
            self._db.expire_all()
            mechanic = self._scope(user)
            if mechanic is None:
                raise not_found()
        else:
            case = self._resources.get(DiagnosticCase, case_id)
        if case is None:
            raise not_found()
        access = self._evaluate(user, mechanic, case, assignment)
        if access is None or (scope is not None and not access.allows(scope)):
            raise not_found()
        return access

    def accessible_cases(self, user: User) -> list[CaseAccess]:
        mechanic = self._scope(user)
        if mechanic is None or mechanic.verification_status != VerificationStatus.VERIFIED.value:
            return []
        found: list[CaseAccess] = []
        seen: set[uuid.UUID] = set()
        for assignment in self._repo.mechanic_assignments(
            mechanic.mechanic_id, VISIBLE_ASSIGNMENTS
        ):
            if assignment.case_id in seen:
                continue
            seen.add(assignment.case_id)
            case = self._resources.get(DiagnosticCase, assignment.case_id)
            if case is None:
                continue
            access = self._evaluate(user, mechanic, case, assignment)
            if access is not None:
                found.append(access)
        return found
