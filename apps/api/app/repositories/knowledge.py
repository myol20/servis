import uuid

from sqlalchemy import and_, func, select
from sqlalchemy.orm import joinedload

from app.models import (
    FaultKnowledge,
    FaultSymptomLink,
    FaultVariantScope,
    KbRelease,
    KnowledgeReview,
    KnowledgeSource,
    KnowledgeVersion,
    User,
    VehicleModel,
    VehicleVariant,
)
from app.models.enums import ReleaseAction, ReviewStatus
from app.repositories.vehicle import _Repository


class KnowledgeRepository(_Repository):
    def get(self, fault_id: uuid.UUID) -> FaultKnowledge | None:
        return self._db.get(FaultKnowledge, fault_id)

    def lock(self, fault_id: uuid.UUID) -> FaultKnowledge | None:
        return self._db.scalar(
            select(FaultKnowledge)
            .where(FaultKnowledge.id == fault_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    def faults(
        self, status: ReviewStatus | None, limit: int, offset: int
    ) -> tuple[list[FaultKnowledge], int]:
        query = select(FaultKnowledge)
        if status is not None:
            query = query.where(FaultKnowledge.review_status == status.value)
        query = query.order_by(FaultKnowledge.updated_at.desc(), FaultKnowledge.id)
        return self._page(query, limit, offset)

    def scopes(self, fault_id: uuid.UUID) -> list[FaultVariantScope]:
        return list(
            self._db.scalars(
                select(FaultVariantScope)
                .where(FaultVariantScope.fault_id == fault_id)
                .order_by(FaultVariantScope.created_at, FaultVariantScope.id)
            )
        )

    def links(self, fault_id: uuid.UUID) -> list[FaultSymptomLink]:
        return list(
            self._db.scalars(
                select(FaultSymptomLink)
                .where(FaultSymptomLink.fault_id == fault_id)
                .order_by(FaultSymptomLink.symptom_code)
            )
        )

    def sources(self, fault_id: uuid.UUID) -> list[KnowledgeSource]:
        return list(
            self._db.scalars(
                select(KnowledgeSource)
                .where(KnowledgeSource.fault_id == fault_id)
                .order_by(KnowledgeSource.created_at, KnowledgeSource.id)
            )
        )

    def reviews(self, fault_id: uuid.UUID) -> list[KnowledgeReview]:
        return list(
            self._db.scalars(
                select(KnowledgeReview)
                .where(KnowledgeReview.fault_id == fault_id)
                .order_by(KnowledgeReview.reviewed_at.desc(), KnowledgeReview.id.desc())
            )
        )

    def latest_review(self, fault_id: uuid.UUID, revision: int) -> KnowledgeReview | None:
        return self._db.scalar(
            select(KnowledgeReview)
            .where(KnowledgeReview.fault_id == fault_id, KnowledgeReview.revision == revision)
            .order_by(KnowledgeReview.reviewed_at.desc(), KnowledgeReview.id.desc())
            .limit(1)
        )

    def versions(self, fault_id: uuid.UUID) -> list[KnowledgeVersion]:
        return list(
            self._db.scalars(
                select(KnowledgeVersion)
                .where(KnowledgeVersion.fault_id == fault_id)
                .order_by(KnowledgeVersion.revision.desc())
            )
        )

    def version(self, fault_id: uuid.UUID, revision: int) -> KnowledgeVersion | None:
        return self._db.scalar(
            select(KnowledgeVersion).where(
                KnowledgeVersion.fault_id == fault_id, KnowledgeVersion.revision == revision
            )
        )

    def live_versions(self) -> list[KnowledgeVersion]:
        """Snapshots currently published; deprecated and superseded ones are excluded."""
        return list(
            self._db.scalars(
                select(KnowledgeVersion)
                .join(
                    FaultKnowledge,
                    and_(
                        FaultKnowledge.id == KnowledgeVersion.fault_id,
                        FaultKnowledge.active_revision == KnowledgeVersion.revision,
                    ),
                )
                .where(FaultKnowledge.review_status != ReviewStatus.DEPRECATED.value)
                .order_by(KnowledgeVersion.fault_id)
            )
        )

    def publish_release(self, version_id: uuid.UUID) -> KbRelease | None:
        return self._db.scalar(
            select(KbRelease).where(
                KbRelease.knowledge_version_id == version_id,
                KbRelease.action == ReleaseAction.PUBLISH.value,
            )
        )

    def latest_release(self) -> KbRelease | None:
        return self._db.scalar(select(KbRelease).order_by(KbRelease.sequence.desc()).limit(1))

    def next_sequence(self) -> int:
        return (self._db.scalar(select(func.max(KbRelease.sequence))) or 0) + 1

    def releases(self, limit: int, offset: int) -> tuple[list[KbRelease], int]:
        return self._page(select(KbRelease).order_by(KbRelease.sequence.desc()), limit, offset)

    def user(self, user_id: uuid.UUID) -> User | None:
        return self._db.get(User, user_id)

    def model_variants(self, model_id: uuid.UUID) -> list[VehicleVariant]:
        return list(
            self._db.scalars(
                select(VehicleVariant)
                .where(VehicleVariant.model_id == model_id)
                .options(joinedload(VehicleVariant.model).joinedload(VehicleModel.make))
            )
        )

    def variant(self, variant_id: uuid.UUID) -> VehicleVariant | None:
        return self._db.scalar(
            select(VehicleVariant)
            .where(VehicleVariant.id == variant_id)
            .options(joinedload(VehicleVariant.model).joinedload(VehicleModel.make))
        )
