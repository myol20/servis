import uuid

from sqlalchemy import Select, exists, select

from app.models import (
    CaseAssignment,
    Consent,
    DiagnosticCase,
    DiagnosticSuggestion,
    KnowledgeVersion,
    LabelRecord,
    RepairOutcome,
    SuggestionFeedback,
    User,
    UserStatus,
)
from app.models.enums import ConsentPurpose, LabelStatus
from app.repositories.vehicle import _Repository

ML_PURPOSE = ConsentPurpose.ML_TRAINING_DATA.value
ML_POLICY_VERSION = "ml-training-v1"
ACTIVE_LABELS = (LabelStatus.PROPOSED.value, LabelStatus.VERIFIED.value, LabelStatus.DISPUTED.value)


def _ml_consent_holders() -> Select[uuid.UUID]:
    return select(Consent.user_id).where(
        Consent.purpose == ML_PURPOSE,
        Consent.policy_version == ML_POLICY_VERSION,
        Consent.withdrawn_at.is_(None),
    )


class FeedbackRepository(_Repository):
    # Consent

    def lock_user(self, user_id: uuid.UUID) -> User | None:
        return self._db.scalar(
            select(User)
            .where(User.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    def user(self, user_id: uuid.UUID) -> User | None:
        return self._db.get(User, user_id)

    def open_ml_consents(self, user_id: uuid.UUID) -> list[Consent]:
        return list(
            self._db.scalars(
                select(Consent)
                .where(
                    Consent.user_id == user_id,
                    Consent.purpose == ML_PURPOSE,
                    Consent.withdrawn_at.is_(None),
                )
                .execution_options(populate_existing=True)
            )
        )

    def ml_consent(self, user_id: uuid.UUID) -> Consent | None:
        """The consent in force; the most recent decision wins."""
        latest = self._db.scalar(
            select(Consent)
            .where(Consent.user_id == user_id, Consent.purpose == ML_PURPOSE)
            .order_by(Consent.granted_at.desc(), Consent.withdrawn_at.is_(None), Consent.id)
            .limit(1)
            .execution_options(populate_existing=True)
        )
        if latest is None or latest.withdrawn_at is not None:
            return None
        if latest.policy_version != ML_POLICY_VERSION:
            return None
        owner = self._db.get(User, user_id)
        if owner is None or owner.status != UserStatus.ACTIVE.value:
            return None
        return latest

    def latest_ml_grant(self, user_id: uuid.UUID) -> Consent | None:
        return self._db.scalar(
            select(Consent)
            .where(Consent.user_id == user_id, Consent.purpose == ML_PURPOSE)
            .order_by(Consent.granted_at.desc())
            .limit(1)
        )

    # Suggestions and feedback

    def latest_suggestions(self, case_id: uuid.UUID) -> list[DiagnosticSuggestion]:
        evaluation_id = self._db.scalar(
            select(DiagnosticSuggestion.evaluation_id)
            .where(DiagnosticSuggestion.case_id == case_id)
            .order_by(DiagnosticSuggestion.created_at.desc(), DiagnosticSuggestion.evaluation_id)
            .limit(1)
        )
        if evaluation_id is None:
            return []
        return list(
            self._db.scalars(
                select(DiagnosticSuggestion)
                .where(
                    DiagnosticSuggestion.case_id == case_id,
                    DiagnosticSuggestion.evaluation_id == evaluation_id,
                )
                .order_by(DiagnosticSuggestion.rank)
            )
        )

    def suggestion(
        self, case_id: uuid.UUID, suggestion_id: uuid.UUID
    ) -> DiagnosticSuggestion | None:
        return self._db.scalar(
            select(DiagnosticSuggestion).where(
                DiagnosticSuggestion.id == suggestion_id, DiagnosticSuggestion.case_id == case_id
            )
        )

    def knowledge_version(self, version_id: uuid.UUID) -> KnowledgeVersion | None:
        return self._db.get(KnowledgeVersion, version_id)

    def feedback(self, suggestion_id: uuid.UUID, author_id: uuid.UUID) -> SuggestionFeedback | None:
        return self._db.scalar(
            select(SuggestionFeedback).where(
                SuggestionFeedback.suggestion_id == suggestion_id,
                SuggestionFeedback.author_user_id == author_id,
            )
        )

    def case_feedback(self, case_id: uuid.UUID) -> list[SuggestionFeedback]:
        return list(
            self._db.scalars(
                select(SuggestionFeedback)
                .where(SuggestionFeedback.case_id == case_id)
                .order_by(SuggestionFeedback.created_at, SuggestionFeedback.id)
            )
        )

    # Labels

    def outcome(self, outcome_id: uuid.UUID) -> RepairOutcome | None:
        return self._db.get(RepairOutcome, outcome_id)

    def case_outcomes(self, case_id: uuid.UUID) -> list[RepairOutcome]:
        return list(
            self._db.scalars(
                select(RepairOutcome)
                .where(RepairOutcome.case_id == case_id)
                .order_by(RepairOutcome.created_at, RepairOutcome.id)
            )
        )

    def assignment(self, assignment_id: uuid.UUID) -> CaseAssignment | None:
        return self._db.get(CaseAssignment, assignment_id)

    def label(self, label_id: uuid.UUID) -> LabelRecord | None:
        return self._db.get(LabelRecord, label_id)

    def case_labels(self, case_id: uuid.UUID) -> list[LabelRecord]:
        return list(
            self._db.scalars(
                select(LabelRecord)
                .where(LabelRecord.case_id == case_id)
                .order_by(LabelRecord.created_at, LabelRecord.id)
                .execution_options(populate_existing=True)
            )
        )

    def dispute_labels(self, case_id: uuid.UUID) -> list[LabelRecord]:
        """Move every open or verified label of the case to ``disputed``."""
        changed = []
        for label in self.case_labels(case_id):
            if label.label_status in {LabelStatus.PROPOSED.value, LabelStatus.VERIFIED.value}:
                label.label_status = LabelStatus.DISPUTED.value
                changed.append(label)
        return changed

    def labeling_queue(
        self, exclude_owner: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[DiagnosticCase], int]:
        query = select(DiagnosticCase).where(
            DiagnosticCase.owner_user_id.in_(_ml_consent_holders()),
            DiagnosticCase.owner_user_id.in_(
                select(User.id).where(User.status == UserStatus.ACTIVE.value)
            ),
            DiagnosticCase.owner_user_id != exclude_owner,
            exists().where(RepairOutcome.case_id == DiagnosticCase.id),
        )
        return self._page(
            query.order_by(DiagnosticCase.created_at.desc(), DiagnosticCase.id), limit, offset
        )

    def labeled_cases(self) -> list[DiagnosticCase]:
        return list(
            self._db.scalars(
                select(DiagnosticCase)
                .where(exists().where(LabelRecord.case_id == DiagnosticCase.id))
                .order_by(DiagnosticCase.created_at, DiagnosticCase.id)
            )
        )
