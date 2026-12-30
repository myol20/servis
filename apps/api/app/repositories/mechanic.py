import uuid
from collections.abc import Collection

from sqlalchemy import select

from app.models import (
    BranchMechanic,
    CaseAssignment,
    CaseMessage,
    CaseShare,
    Consent,
    DiagnosticCase,
    Mechanic,
    MechanicDocument,
    RepairOutcome,
    User,
)
from app.models.enums import AssignmentStatus
from app.repositories.vehicle import _Repository

OPEN_ASSIGNMENTS = (
    AssignmentStatus.OFFERED.value,
    AssignmentStatus.ACCEPTED.value,
    AssignmentStatus.IN_PROGRESS.value,
)
VISIBLE_ASSIGNMENTS = (*OPEN_ASSIGNMENTS, AssignmentStatus.COMPLETED.value)
SHARE_PURPOSE_PREFIX = "case_share."


def share_purpose(scope: str) -> str:
    return f"{SHARE_PURPOSE_PREFIX}{scope}"


class MechanicRepository(_Repository):
    # Mechanics

    def mechanic(self, mechanic_id: uuid.UUID) -> Mechanic | None:
        return self._db.get(Mechanic, mechanic_id)

    def for_user(self, user_id: uuid.UUID) -> Mechanic | None:
        return self._db.scalar(select(Mechanic).where(Mechanic.user_id == user_id))

    def lock_mechanic(self, mechanic_id: uuid.UUID) -> Mechanic | None:
        return self._db.scalar(
            select(Mechanic)
            .where(Mechanic.id == mechanic_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    def mechanics(self, status: str | None, limit: int, offset: int) -> tuple[list[Mechanic], int]:
        query = select(Mechanic)
        if status is not None:
            query = query.where(Mechanic.verification_status == status)
        return self._page(query.order_by(Mechanic.created_at.desc(), Mechanic.id), limit, offset)

    def user(self, user_id: uuid.UUID) -> User | None:
        return self._db.get(User, user_id)

    def user_by_email(self, email: str) -> User | None:
        return self._db.scalar(select(User).where(User.email == email))

    def documents(self, mechanic_id: uuid.UUID) -> list[MechanicDocument]:
        return list(
            self._db.scalars(
                select(MechanicDocument)
                .where(MechanicDocument.mechanic_id == mechanic_id)
                .order_by(MechanicDocument.created_at, MechanicDocument.id)
            )
        )

    def document(self, mechanic_id: uuid.UUID, document_id: uuid.UUID) -> MechanicDocument | None:
        return self._db.scalar(
            select(MechanicDocument).where(
                MechanicDocument.id == document_id, MechanicDocument.mechanic_id == mechanic_id
            )
        )

    def branch_link(self, branch_id: uuid.UUID, mechanic_id: uuid.UUID) -> BranchMechanic | None:
        return self._db.scalar(
            select(BranchMechanic).where(
                BranchMechanic.branch_id == branch_id, BranchMechanic.mechanic_id == mechanic_id
            )
        )

    def branch_mechanics(
        self, branch_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[Mechanic], int]:
        query = (
            select(Mechanic)
            .join(BranchMechanic, BranchMechanic.mechanic_id == Mechanic.id)
            .where(BranchMechanic.branch_id == branch_id)
            .order_by(BranchMechanic.created_at, Mechanic.id)
        )
        return self._page(query, limit, offset)

    # Assignments

    def assignment(self, assignment_id: uuid.UUID) -> CaseAssignment | None:
        return self._db.get(CaseAssignment, assignment_id)

    def visible_assignment(
        self, case_id: uuid.UUID, mechanic_id: uuid.UUID
    ) -> CaseAssignment | None:
        return self._db.scalar(
            select(CaseAssignment)
            .where(
                CaseAssignment.case_id == case_id,
                CaseAssignment.mechanic_id == mechanic_id,
                CaseAssignment.status.in_(VISIBLE_ASSIGNMENTS),
            )
            .order_by(CaseAssignment.assigned_at.desc(), CaseAssignment.id)
            .limit(1)
        )

    def mechanic_assignments(
        self, mechanic_id: uuid.UUID, statuses: Collection[str] | None = None
    ) -> list[CaseAssignment]:
        query = select(CaseAssignment).where(CaseAssignment.mechanic_id == mechanic_id)
        if statuses is not None:
            query = query.where(CaseAssignment.status.in_(statuses))
        return list(
            self._db.scalars(query.order_by(CaseAssignment.assigned_at.desc(), CaseAssignment.id))
        )

    def case_assignments(self, case_id: uuid.UUID) -> list[CaseAssignment]:
        return list(
            self._db.scalars(
                select(CaseAssignment)
                .where(CaseAssignment.case_id == case_id)
                .order_by(CaseAssignment.assigned_at.desc(), CaseAssignment.id)
            )
        )

    def branch_assignments(
        self, branch_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[CaseAssignment], int]:
        query = (
            select(CaseAssignment)
            .where(CaseAssignment.branch_id == branch_id)
            .order_by(CaseAssignment.assigned_at.desc(), CaseAssignment.id)
        )
        return self._page(query, limit, offset)

    def open_for_appointment(self, appointment_id: uuid.UUID) -> CaseAssignment | None:
        return self._db.scalar(
            select(CaseAssignment)
            .where(
                CaseAssignment.appointment_id == appointment_id,
                CaseAssignment.status.in_(OPEN_ASSIGNMENTS),
            )
            .limit(1)
        )

    # Shares

    def active_shares(
        self, assignment_id: uuid.UUID, owner_id: uuid.UUID
    ) -> list[tuple[CaseShare, Consent]]:
        rows = self._db.execute(
            select(CaseShare, Consent)
            .join(Consent, Consent.id == CaseShare.consent_id)
            .where(
                CaseShare.assignment_id == assignment_id,
                Consent.user_id == owner_id,
                Consent.withdrawn_at.is_(None),
            )
            .execution_options(populate_existing=True)
        ).all()
        return [
            (share, consent)
            for share, consent in rows
            if consent.purpose == share_purpose(share.scope)
        ]

    # Messages and outcomes

    def messages(
        self, assignment_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[CaseMessage], int]:
        query = (
            select(CaseMessage)
            .where(CaseMessage.assignment_id == assignment_id)
            .order_by(CaseMessage.created_at, CaseMessage.id)
        )
        return self._page(query, limit, offset)

    def outcome(self, assignment_id: uuid.UUID) -> RepairOutcome | None:
        return self._db.scalar(
            select(RepairOutcome).where(RepairOutcome.assignment_id == assignment_id)
        )

    def mechanic_outcomes(self, mechanic_id: uuid.UUID) -> list[RepairOutcome]:
        return list(
            self._db.scalars(select(RepairOutcome).where(RepairOutcome.mechanic_id == mechanic_id))
        )

    def recorded_faults(self, case_ids: Collection[uuid.UUID]) -> dict[uuid.UUID, uuid.UUID]:
        """Latest fault a mechanic recorded per case; disputed outcomes are excluded."""
        if not case_ids:
            return {}
        rows = self._db.execute(
            select(RepairOutcome.case_id, RepairOutcome.confirmed_fault_id)
            .where(
                RepairOutcome.case_id.in_(case_ids),
                RepairOutcome.confirmed_fault_id.is_not(None),
                RepairOutcome.customer_disputed_at.is_(None),
            )
            .order_by(RepairOutcome.created_at, RepairOutcome.id)
        )
        return {case_id: fault_id for case_id, fault_id in rows if fault_id is not None}

    def vehicle_faults(self, vehicle_id: uuid.UUID) -> set[uuid.UUID]:
        cases = self._db.scalars(
            select(DiagnosticCase.id).where(DiagnosticCase.vehicle_id == vehicle_id)
        )
        return set(self.recorded_faults(list(cases)).values())
