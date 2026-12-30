import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import Boolean, Float, Select, and_, bindparam, exists, func, or_, select
from sqlalchemy.orm import Session, lazyload

from app.models import (
    Appointment,
    Consent,
    PhoneVerification,
    ServiceApplication,
    ServiceBranch,
    ServiceCompany,
    ServiceDocument,
    ServiceSpecialty,
    VerificationStatus,
)
from app.models.enums import ApplicationStatus, AppointmentStatus
from app.models.geo import GeoPoint, GeoPointType, distance_m
from app.repositories.vehicle import _Repository

ACTIVE_APPOINTMENTS = (AppointmentStatus.REQUESTED.value, AppointmentStatus.CONFIRMED.value)
OPEN_APPLICATIONS = (ApplicationStatus.SUBMITTED.value, ApplicationStatus.IN_REVIEW.value)


class ServiceRepository(_Repository):
    def __init__(self, db: Session, *, allow_synthetic: bool) -> None:
        super().__init__(db)
        self._allow_synthetic = allow_synthetic

    # Public search

    def _listed(self, specialty: str | None = None) -> Select[ServiceBranch]:
        verified = VerificationStatus.VERIFIED.value
        query = (
            select(ServiceBranch)
            .join(ServiceCompany, ServiceCompany.id == ServiceBranch.company_id)
            .where(
                ServiceBranch.active.is_(True),
                ServiceBranch.verification_status == verified,
                ServiceCompany.verification_status == verified,
            )
        )
        if not self._allow_synthetic:
            query = query.where(ServiceCompany.is_synthetic.is_(False))
        if specialty is not None:
            query = query.where(
                exists().where(
                    ServiceSpecialty.branch_id == ServiceBranch.id,
                    ServiceSpecialty.specialty_code == specialty,
                )
            )
        return query

    def listed_branches(self, limit: int) -> tuple[list[ServiceBranch], int]:
        return self._page(
            self._listed().order_by(ServiceBranch.name, ServiceBranch.id), limit, offset=0
        )

    def listed_branch(self, branch_id: uuid.UUID) -> ServiceBranch | None:
        return self._db.scalar(self._listed().where(ServiceBranch.id == branch_id))

    def nearby(
        self,
        origin: GeoPoint,
        radius_m: float,
        specialty: str | None,
        limit: int,
        offset: int,
        *,
        sponsored_only: bool = False,
    ) -> tuple[list[tuple[ServiceBranch, float]], int]:
        query = self._listed(specialty).where(ServiceBranch.location_geography.is_not(None))
        if sponsored_only:
            query = query.where(ServiceBranch.is_sponsored.is_(True))

        if self._db.get_bind().dialect.name != "postgresql":
            found = [
                (branch, distance_m(origin, branch.location_geography))
                for branch in self._db.scalars(query)
                if branch.location_geography is not None
            ]
            found = sorted(
                (row for row in found if row[1] <= radius_m),
                key=lambda row: (row[1], row[0].name, row[0].id),
            )
            return found[offset : offset + limit], len(found)

        point = bindparam("origin", origin, type_=GeoPointType())
        column = ServiceBranch.location_geography
        query = query.where(func.ST_DWithin(column, point, float(radius_m), type_=Boolean))
        distance = func.ST_Distance(column, point, type_=Float)
        total = self._db.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = self._db.execute(
            query.add_columns(distance)
            .order_by(distance, ServiceBranch.name, ServiceBranch.id)
            .limit(limit)
            .offset(offset)
        ).all()
        return [(row[0], float(row[1])) for row in rows], total

    def regions(self) -> list[tuple[str, str]]:
        listed = self._listed().with_only_columns(ServiceBranch.city, ServiceBranch.district)
        rows = self._db.execute(listed.distinct().order_by(ServiceBranch.city)).all()
        return [(city, district) for city, district in rows]

    def in_regions(
        self,
        pairs: Sequence[tuple[str, str]],
        specialty: str | None,
        limit: int,
        offset: int,
        *,
        sponsored_only: bool = False,
    ) -> tuple[list[ServiceBranch], int]:
        if not pairs:
            return [], 0
        query = self._listed(specialty).where(
            or_(
                *(
                    and_(ServiceBranch.city == city, ServiceBranch.district == district)
                    for city, district in pairs
                )
            )
        )
        if sponsored_only:
            query = query.where(ServiceBranch.is_sponsored.is_(True))
        return self._page(query.order_by(ServiceBranch.name, ServiceBranch.id), limit, offset)

    # Consents

    def active_consent(self, user_id: uuid.UUID, purpose: str) -> Consent | None:
        return self._db.scalar(
            select(Consent)
            .where(
                Consent.user_id == user_id,
                Consent.purpose == purpose,
                Consent.withdrawn_at.is_(None),
            )
            .order_by(Consent.granted_at.desc())
            .limit(1)
        )

    def active_consents(self, user_id: uuid.UUID, purpose: str) -> list[Consent]:
        return list(
            self._db.scalars(
                select(Consent).where(
                    Consent.user_id == user_id,
                    Consent.purpose == purpose,
                    Consent.withdrawn_at.is_(None),
                )
            )
        )

    def consent(self, consent_id: uuid.UUID) -> Consent | None:
        return self._db.get(Consent, consent_id)

    # Management

    def company(self, company_id: uuid.UUID) -> ServiceCompany | None:
        return self._db.get(ServiceCompany, company_id)

    def branch(self, branch_id: uuid.UUID) -> ServiceBranch | None:
        return self._db.get(ServiceBranch, branch_id)

    def lock_branch(self, branch_id: uuid.UUID) -> ServiceBranch | None:
        return self._db.scalar(
            select(ServiceBranch)
            .options(lazyload(ServiceBranch.company))
            .where(ServiceBranch.id == branch_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    def managed_branches(
        self, manager_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[ServiceBranch], int]:
        query = (
            select(ServiceBranch)
            .join(ServiceCompany, ServiceCompany.id == ServiceBranch.company_id)
            .where(ServiceCompany.manager_user_id == manager_id)
            .order_by(ServiceBranch.created_at, ServiceBranch.id)
        )
        return self._page(query, limit, offset)

    def application(self, application_id: uuid.UUID) -> ServiceApplication | None:
        return self._db.get(ServiceApplication, application_id)

    def open_application(self, branch_id: uuid.UUID) -> ServiceApplication | None:
        return self._db.scalar(
            select(ServiceApplication)
            .where(
                ServiceApplication.branch_id == branch_id,
                ServiceApplication.status.in_(OPEN_APPLICATIONS),
            )
            .limit(1)
        )

    def latest_application_id(self, branch_id: uuid.UUID) -> uuid.UUID | None:
        return self._db.scalar(
            select(ServiceApplication.id)
            .where(ServiceApplication.branch_id == branch_id)
            .order_by(ServiceApplication.created_at.desc(), ServiceApplication.id.desc())
            .limit(1)
        )

    def applications(
        self, manager_id: uuid.UUID | None, status: str | None, limit: int, offset: int
    ) -> tuple[list[ServiceApplication], int]:
        query = select(ServiceApplication)
        if manager_id is not None:
            query = query.join(
                ServiceCompany, ServiceCompany.id == ServiceApplication.company_id
            ).where(ServiceCompany.manager_user_id == manager_id)
        if status is not None:
            query = query.where(ServiceApplication.status == status)
        query = query.order_by(ServiceApplication.created_at.desc(), ServiceApplication.id)
        return self._page(query, limit, offset)

    def documents(self, application_id: uuid.UUID) -> list[ServiceDocument]:
        return list(
            self._db.scalars(
                select(ServiceDocument)
                .where(ServiceDocument.application_id == application_id)
                .order_by(ServiceDocument.created_at, ServiceDocument.id)
            )
        )

    def document(self, application_id: uuid.UUID, document_id: uuid.UUID) -> ServiceDocument | None:
        return self._db.scalar(
            select(ServiceDocument).where(
                ServiceDocument.id == document_id,
                ServiceDocument.application_id == application_id,
            )
        )

    def latest_verification(self, branch_id: uuid.UUID) -> PhoneVerification | None:
        return self._db.scalar(
            select(PhoneVerification)
            .where(PhoneVerification.branch_id == branch_id)
            .order_by(PhoneVerification.created_at.desc(), PhoneVerification.id.desc())
            .limit(1)
        )

    def phone_verified(self, branch: ServiceBranch) -> bool:
        if branch.phone is None:
            return False
        found = self._db.scalar(
            select(PhoneVerification.id)
            .where(
                PhoneVerification.branch_id == branch.id,
                PhoneVerification.phone == branch.phone,
                PhoneVerification.verified_at.is_not(None),
            )
            .limit(1)
        )
        return found is not None

    # Appointments

    def appointment(self, appointment_id: uuid.UUID) -> Appointment | None:
        return self._db.get(Appointment, appointment_id)

    def booked_between(
        self, branch_id: uuid.UUID, start: datetime, end: datetime
    ) -> list[datetime]:
        return list(
            self._db.scalars(
                select(Appointment.requested_at).where(
                    Appointment.branch_id == branch_id,
                    Appointment.status.in_(ACTIVE_APPOINTMENTS),
                    Appointment.requested_at >= start,
                    Appointment.requested_at < end,
                )
            )
        )

    def has_active_appointment(self, case_id: uuid.UUID, branch_id: uuid.UUID) -> bool:
        found = self._db.scalar(
            select(Appointment.id)
            .where(
                Appointment.case_id == case_id,
                Appointment.branch_id == branch_id,
                Appointment.status.in_(ACTIVE_APPOINTMENTS),
            )
            .limit(1)
        )
        return found is not None

    def user_appointments(
        self, user_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[Appointment], int]:
        query = (
            select(Appointment)
            .where(Appointment.user_id == user_id)
            .order_by(Appointment.created_at.desc(), Appointment.id)
        )
        return self._page(query, limit, offset)

    def branch_appointments(
        self, branch_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[Appointment], int]:
        query = (
            select(Appointment)
            .join(Consent, Consent.id == Appointment.consent_id)
            .where(Appointment.branch_id == branch_id, Consent.withdrawn_at.is_(None))
            .order_by(Appointment.requested_at, Appointment.id)
        )
        return self._page(query, limit, offset)
