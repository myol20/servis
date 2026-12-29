import uuid

from sqlalchemy import func, select

from app.models import CaseAttachment, CaseSymptom, DiagnosticCase, TriageRecord
from app.repositories.vehicle import _Repository


class DiagnosticRepository(_Repository):
    def for_owner(
        self, owner_id: uuid.UUID, vehicle_id: uuid.UUID | None, limit: int, offset: int
    ) -> tuple[list[DiagnosticCase], int]:
        query = select(DiagnosticCase).where(DiagnosticCase.owner_user_id == owner_id)
        if vehicle_id is not None:
            query = query.where(DiagnosticCase.vehicle_id == vehicle_id)
        query = query.order_by(DiagnosticCase.created_at.desc(), DiagnosticCase.id)
        return self._page(query, limit, offset)

    def lock(self, case_id: uuid.UUID) -> DiagnosticCase | None:
        return self._db.scalar(
            select(DiagnosticCase)
            .where(DiagnosticCase.id == case_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    def symptoms(self, case_id: uuid.UUID) -> list[CaseSymptom]:
        return list(
            self._db.scalars(
                select(CaseSymptom)
                .where(CaseSymptom.case_id == case_id)
                .order_by(CaseSymptom.created_at, CaseSymptom.symptom_code)
            )
        )

    def latest_triage(self, case_id: uuid.UUID) -> TriageRecord | None:
        return self._db.scalar(
            select(TriageRecord)
            .where(TriageRecord.case_id == case_id)
            .order_by(TriageRecord.created_at.desc(), TriageRecord.id.desc())
            .limit(1)
        )

    def attachments(self, case_id: uuid.UUID) -> list[CaseAttachment]:
        return list(
            self._db.scalars(
                select(CaseAttachment)
                .where(CaseAttachment.case_id == case_id)
                .order_by(CaseAttachment.created_at, CaseAttachment.id)
            )
        )

    def attachment_count(self, case_id: uuid.UUID) -> int:
        return (
            self._db.scalar(
                select(func.count())
                .select_from(CaseAttachment)
                .where(CaseAttachment.case_id == case_id)
            )
            or 0
        )

    def attachment(self, case_id: uuid.UUID, attachment_id: uuid.UUID) -> CaseAttachment | None:
        return self._db.scalar(
            select(CaseAttachment).where(
                CaseAttachment.id == attachment_id, CaseAttachment.case_id == case_id
            )
        )

    def storage_keys_for_vehicle(self, vehicle_id: uuid.UUID) -> list[str]:
        return list(
            self._db.scalars(
                select(CaseAttachment.storage_key)
                .join(DiagnosticCase, DiagnosticCase.id == CaseAttachment.case_id)
                .where(DiagnosticCase.vehicle_id == vehicle_id)
            )
        )
