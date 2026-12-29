"""faz 07 service network

Revision ID: 0006_faz07
Revises: 0005_faz06
Create Date: 2026-12-29 19:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0006_faz07"
down_revision: str | Sequence[str] | None = "0005_faz06"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SPECIALTIES = (
    "('general', 'engine', 'transmission', 'brakes', 'suspension', "
    "'electrical', 'climate', 'tires', 'body')"
)
APPLICATION_STATUSES = "('submitted', 'in_review', 'approved', 'rejected', 'suspended')"
DOCUMENT_TYPES = "('tax_certificate', 'business_license', 'other')"
APPOINTMENT_STATUSES = "('requested', 'confirmed', 'rejected', 'cancelled')"


class Geography(sa.types.UserDefinedType[str]):
    cache_ok = True

    def get_col_spec(self, **_: object) -> str:
        return "geography(Point,4326)"


def _json() -> sa.types.TypeEngine[object]:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _timestamp(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _fk(table: str, column: str, target: str, ondelete: str = "CASCADE") -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete=ondelete
    )


def _check(table: str, name: str, condition: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(condition, name=op.f(f"ck_{table}_{name}"))


def _pk(table: str) -> sa.PrimaryKeyConstraint:
    return sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}"))


def _index(table: str, column: str) -> None:
    op.create_index(op.f(f"ix_{table}_{column}"), table, [column])


def upgrade() -> None:
    bind = op.get_bind()
    postgres = bind.dialect.name == "postgresql"
    if postgres:
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.add_column(
        "service_companies",
        sa.Column("is_synthetic", sa.Boolean(), server_default=sa.false(), nullable=False),
    )

    geography: sa.types.TypeEngine[object] = Geography() if postgres else sa.Text()
    with op.batch_alter_table("service_branches") as batch:
        batch.add_column(sa.Column("location_geography", geography, nullable=True))
        batch.add_column(
            sa.Column(
                "verification_status",
                sa.String(length=16),
                server_default="pending",
                nullable=False,
            )
        )
        batch.add_column(sa.Column("capacity_per_day", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("service_area_km", sa.Integer(), nullable=True))
        batch.add_column(
            sa.Column("is_sponsored", sa.Boolean(), server_default=sa.false(), nullable=False)
        )
        batch.create_check_constraint(
            op.f("ck_service_branches_verification_status"),
            "verification_status IN ('pending', 'verified', 'suspended')",
        )
        batch.create_check_constraint(
            op.f("ck_service_branches_capacity_non_negative"),
            "capacity_per_day IS NULL OR capacity_per_day >= 0",
        )
        batch.create_check_constraint(
            op.f("ck_service_branches_service_area_positive"),
            "service_area_km IS NULL OR service_area_km > 0",
        )
    op.create_index(
        "ix_service_branches_location_geography",
        "service_branches",
        ["location_geography"],
        postgresql_using="gist",
    )
    op.create_index("ix_service_branches_city_district", "service_branches", ["city", "district"])

    # Branches created before this revision inherit their company's verification state.
    branches = sa.table(
        "service_branches", sa.column("company_id"), sa.column("verification_status")
    )
    companies = sa.table("service_companies", sa.column("id"), sa.column("verification_status"))
    op.execute(
        branches.update().values(
            verification_status=sa.select(companies.c.verification_status)
            .where(companies.c.id == branches.c.company_id)
            .scalar_subquery()
        )
    )

    table = "service_specialties"
    op.create_table(
        table,
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("specialty_code", sa.String(length=32), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        _timestamp("created_at"),
        _check(table, "specialty_code", f"specialty_code IN {SPECIALTIES}"),
        _fk(table, "branch_id", "service_branches"),
        _pk(table),
        sa.UniqueConstraint("branch_id", "specialty_code", name=op.f(f"uq_{table}_branch_id")),
    )
    _index(table, "specialty_code")

    table = "service_applications"
    op.create_table(
        table,
        sa.Column("company_id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("applicant_user_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="submitted", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        _timestamp("updated_at"),
        sa.Column("id", sa.Uuid(), nullable=False),
        _timestamp("created_at"),
        _check(table, "status", f"status IN {APPLICATION_STATUSES}"),
        _fk(table, "company_id", "service_companies"),
        _fk(table, "branch_id", "service_branches"),
        _fk(table, "applicant_user_id", "users", "SET NULL"),
        _fk(table, "reviewed_by_user_id", "users", "SET NULL"),
        _pk(table),
    )
    op.create_index(f"ix_{table}_status_created_at", table, ["status", "created_at"])
    _index(table, "company_id")
    _index(table, "branch_id")
    _index(table, "applicant_user_id")

    table = "service_documents"
    op.create_table(
        table,
        sa.Column("application_id", sa.Uuid(), nullable=False),
        sa.Column("document_type", sa.String(length=32), nullable=False),
        sa.Column("storage_key", sa.String(length=128), nullable=False),
        sa.Column("media_type", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        _timestamp("created_at"),
        _check(table, "document_type", f"document_type IN {DOCUMENT_TYPES}"),
        _check(table, "size_bytes_positive", "size_bytes > 0"),
        _fk(table, "application_id", "service_applications"),
        _fk(table, "uploaded_by_user_id", "users", "SET NULL"),
        _pk(table),
        sa.UniqueConstraint("storage_key", name=op.f(f"uq_{table}_storage_key")),
    )
    _index(table, "application_id")

    table = "phone_verifications"
    op.create_table(
        table,
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("phone", sa.String(length=32), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        _timestamp("created_at"),
        _check(table, "attempts_non_negative", "attempts >= 0"),
        _fk(table, "branch_id", "service_branches"),
        _fk(table, "requested_by_user_id", "users", "SET NULL"),
        _pk(table),
    )
    op.create_index(f"ix_{table}_branch_id_created_at", table, ["branch_id", "created_at"])

    table = "appointments"
    op.create_table(
        table,
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("consent_id", sa.Uuid(), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="requested", nullable=False),
        sa.Column("shared_data_json", _json(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        _timestamp("created_at"),
        _check(table, "status", f"status IN {APPOINTMENT_STATUSES}"),
        _fk(table, "case_id", "diagnostic_cases"),
        _fk(table, "branch_id", "service_branches"),
        _fk(table, "user_id", "users"),
        _fk(table, "consent_id", "consents"),
        _pk(table),
        sa.UniqueConstraint("consent_id", name=op.f(f"uq_{table}_consent_id")),
    )
    op.create_index(f"ix_{table}_branch_id_requested_at", table, ["branch_id", "requested_at"])
    op.create_index(f"ix_{table}_user_id_created_at", table, ["user_id", "created_at"])
    _index(table, "case_id")


def downgrade() -> None:
    for table in (
        "appointments",
        "phone_verifications",
        "service_documents",
        "service_applications",
        "service_specialties",
    ):
        op.drop_table(table)

    op.drop_index("ix_service_branches_city_district", table_name="service_branches")
    op.drop_index("ix_service_branches_location_geography", table_name="service_branches")
    with op.batch_alter_table("service_branches") as batch:
        for name in ("service_area_positive", "capacity_non_negative", "verification_status"):
            batch.drop_constraint(op.f(f"ck_service_branches_{name}"), type_="check")
        for column in (
            "is_sponsored",
            "service_area_km",
            "capacity_per_day",
            "verification_status",
            "location_geography",
        ):
            batch.drop_column(column)
    with op.batch_alter_table("service_companies") as batch:
        batch.drop_column("is_synthetic")
