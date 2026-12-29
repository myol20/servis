import uuid
from typing import Any

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, JsonType, UUIDPrimaryKey, enum_check
from app.models.enums import VerificationStatus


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


class ServiceBranch(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "service_branches"

    company_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_companies.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str | None] = mapped_column(String(500))
    city: Mapped[str] = mapped_column(String(100))
    district: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(32))
    hours_json: Mapped[dict[str, Any] | None] = mapped_column(JsonType)
    active: Mapped[bool] = mapped_column(default=False, server_default=false())

    company: Mapped[ServiceCompany] = relationship(lazy="joined")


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


class BranchMechanic(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "branch_mechanics"
    __table_args__ = (UniqueConstraint("branch_id", "mechanic_id"),)

    branch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_branches.id", ondelete="CASCADE")
    )
    mechanic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mechanics.id", ondelete="CASCADE"), index=True
    )
