import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, JsonType, UUIDPrimaryKey, enum_check, utcnow
from app.models.enums import (
    ApplicationStatus,
    AppointmentStatus,
    DocumentType,
    ServiceSpecialtyCode,
    VerificationStatus,
)
from app.models.geo import GeoPoint, GeoPointType


class ServiceCompany(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "service_companies"
    __table_args__ = (enum_check("verification_status", VerificationStatus),)

    legal_name: Mapped[str] = mapped_column(String(200))
    verification_status: Mapped[str] = mapped_column(
        String(16),
        default=VerificationStatus.PENDING.value,
        server_default=VerificationStatus.PENDING.value,
    )
    manager_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    is_synthetic: Mapped[bool] = mapped_column(default=False, server_default=false())


class ServiceBranch(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "service_branches"
    __table_args__ = (
        enum_check("verification_status", VerificationStatus),
        CheckConstraint(
            "capacity_per_day IS NULL OR capacity_per_day >= 0", name="capacity_non_negative"
        ),
        CheckConstraint(
            "service_area_km IS NULL OR service_area_km > 0", name="service_area_positive"
        ),
        Index(
            "ix_service_branches_location_geography",
            "location_geography",
            postgresql_using="gist",
        ),
        Index("ix_service_branches_city_district", "city", "district"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_companies.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str | None] = mapped_column(String(500))
    city: Mapped[str] = mapped_column(String(100))
    district: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(32))
    # Weekday (mon..sun) -> {"open": "HH:MM", "close": "HH:MM"}; missing days are closed.
    hours_json: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    active: Mapped[bool] = mapped_column(default=False, server_default=false())
    location_geography: Mapped[GeoPoint | None] = mapped_column(GeoPointType())
    verification_status: Mapped[str] = mapped_column(
        String(16),
        default=VerificationStatus.PENDING.value,
        server_default=VerificationStatus.PENDING.value,
    )
    capacity_per_day: Mapped[int | None]
    service_area_km: Mapped[int | None]
    is_sponsored: Mapped[bool] = mapped_column(default=False, server_default=false())

    company: Mapped[ServiceCompany] = relationship(lazy="joined")
    specialties: Mapped[list["ServiceSpecialty"]] = relationship(
        lazy="selectin",
        cascade="all, delete-orphan",
        order_by="ServiceSpecialty.specialty_code",
        passive_deletes=True,
    )


class ServiceSpecialty(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "service_specialties"
    __table_args__ = (
        UniqueConstraint("branch_id", "specialty_code"),
        enum_check("specialty_code", ServiceSpecialtyCode),
    )

    branch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_branches.id", ondelete="CASCADE")
    )
    specialty_code: Mapped[str] = mapped_column(String(32), index=True)


class ServiceApplication(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "service_applications"
    __table_args__ = (
        enum_check("status", ApplicationStatus),
        Index("ix_service_applications_status_created_at", "status", "created_at"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_companies.id", ondelete="CASCADE"), index=True
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_branches.id", ondelete="CASCADE"), index=True
    )
    applicant_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(
        String(16),
        default=ApplicationStatus.SUBMITTED.value,
        server_default=ApplicationStatus.SUBMITTED.value,
    )
    notes: Mapped[str | None] = mapped_column(Text)
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None]
    updated_at: Mapped[datetime] = mapped_column(
        default=utcnow, onupdate=utcnow, server_default=func.now()
    )

    branch: Mapped[ServiceBranch] = relationship(lazy="joined")


class ServiceDocument(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "service_documents"
    __table_args__ = (
        enum_check("document_type", DocumentType),
        CheckConstraint("size_bytes > 0", name="size_bytes_positive"),
    )

    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_applications.id", ondelete="CASCADE"), index=True
    )
    document_type: Mapped[str] = mapped_column(String(32))
    storage_key: Mapped[str] = mapped_column(String(128), unique=True)
    media_type: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int]
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class PhoneVerification(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "phone_verifications"
    __table_args__ = (
        CheckConstraint("attempts >= 0", name="attempts_non_negative"),
        Index("ix_phone_verifications_branch_id_created_at", "branch_id", "created_at"),
    )

    branch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_branches.id", ondelete="CASCADE")
    )
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    phone: Mapped[str] = mapped_column(String(32))
    code_hash: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    expires_at: Mapped[datetime]
    verified_at: Mapped[datetime | None]


class Appointment(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "appointments"
    __table_args__ = (
        enum_check("status", AppointmentStatus),
        Index("ix_appointments_branch_id_requested_at", "branch_id", "requested_at"),
        Index("ix_appointments_user_id_created_at", "user_id", "created_at"),
    )

    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostic_cases.id", ondelete="CASCADE"), index=True
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_branches.id", ondelete="CASCADE")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    consent_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consents.id", ondelete="CASCADE"), unique=True
    )
    requested_at: Mapped[datetime]
    confirmed_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(
        String(16),
        default=AppointmentStatus.REQUESTED.value,
        server_default=AppointmentStatus.REQUESTED.value,
    )
    # Exactly the fields the user approved; emptied when consent is withdrawn.
    shared_data_json: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict)

    branch: Mapped[ServiceBranch] = relationship(lazy="joined")


class Mechanic(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "mechanics"
    __table_args__ = (enum_check("verification_status", VerificationStatus),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    verification_status: Mapped[str] = mapped_column(
        String(16),
        default=VerificationStatus.PENDING.value,
        server_default=VerificationStatus.PENDING.value,
    )
    credentials_summary: Mapped[str | None] = mapped_column(Text)
    # ServiceSpecialtyCode values reviewed by the platform admin.
    specialties: Mapped[list[str] | None] = mapped_column(JsonType)
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None]


class BranchMechanic(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "branch_mechanics"
    __table_args__ = (UniqueConstraint("branch_id", "mechanic_id"),)

    branch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_branches.id", ondelete="CASCADE")
    )
    mechanic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mechanics.id", ondelete="CASCADE"), index=True
    )
