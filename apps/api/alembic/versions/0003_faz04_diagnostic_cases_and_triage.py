"""faz 04 diagnostic cases and triage

Revision ID: 0003_faz04
Revises: 0002_faz03
Create Date: 2026-12-29 17:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_faz04"
down_revision: str | Sequence[str] | None = "0002_faz03"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LEVELS = "('normal', 'caution', 'urgent', 'emergency')"


def _json() -> sa.types.TypeEngine[object]:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _timestamp(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _case_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["case_id"],
        ["diagnostic_cases.id"],
        name=op.f(f"fk_{table}_case_id_diagnostic_cases"),
        ondelete="CASCADE",
    )


def upgrade() -> None:
    op.create_table(
        "diagnostic_cases",
        sa.Column("vehicle_id", sa.Uuid(), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("mileage_km", sa.Integer(), nullable=True),
        sa.Column("warning_lights", _json(), nullable=False),
        sa.Column("triage_answers", _json(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="open", nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        _timestamp("updated_at"),
        sa.Column("id", sa.Uuid(), nullable=False),
        _timestamp("created_at"),
        sa.CheckConstraint(
            "mileage_km IS NULL OR mileage_km >= 0",
            name=op.f("ck_diagnostic_cases_mileage_km_non_negative"),
        ),
        sa.CheckConstraint("status IN ('open', 'closed')", name=op.f("ck_diagnostic_cases_status")),
        sa.CheckConstraint(f"severity IN {LEVELS}", name=op.f("ck_diagnostic_cases_severity")),
        sa.ForeignKeyConstraint(
            ["owner_user_id"],
            ["users.id"],
            name=op.f("fk_diagnostic_cases_owner_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["vehicle_id"],
            ["vehicles.id"],
            name=op.f("fk_diagnostic_cases_vehicle_id_vehicles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_diagnostic_cases")),
    )
    op.create_index(
        "ix_diagnostic_cases_owner_user_id_created_at",
        "diagnostic_cases",
        ["owner_user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_diagnostic_cases_vehicle_id"), "diagnostic_cases", ["vehicle_id"], unique=False
    )

    op.create_table(
        "case_symptoms",
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("symptom_code", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("conditions_json", _json(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        _timestamp("created_at"),
        sa.CheckConstraint(
            "severity IN ('low', 'medium', 'high')", name=op.f("ck_case_symptoms_severity")
        ),
        _case_fk("case_symptoms"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_case_symptoms")),
        sa.UniqueConstraint("case_id", "symptom_code", name=op.f("uq_case_symptoms_case_id")),
    )

    op.create_table(
        "case_attachments",
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("storage_key", sa.String(length=128), nullable=False),
        sa.Column("media_type", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("consent_status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("consent_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        _timestamp("created_at"),
        sa.CheckConstraint(
            "consent_status IN ('pending', 'granted', 'revoked')",
            name=op.f("ck_case_attachments_consent_status"),
        ),
        sa.CheckConstraint("size_bytes > 0", name=op.f("ck_case_attachments_size_bytes_positive")),
        _case_fk("case_attachments"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_case_attachments")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_case_attachments_storage_key")),
    )
    op.create_index(
        op.f("ix_case_attachments_case_id"), "case_attachments", ["case_id"], unique=False
    )

    op.create_table(
        "triage_results",
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("matched_rule_ids", _json(), nullable=False),
        sa.Column("rules_version", sa.String(length=32), nullable=False),
        sa.Column("result_json", _json(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        _timestamp("created_at"),
        sa.CheckConstraint(f"level IN {LEVELS}", name=op.f("ck_triage_results_level")),
        _case_fk("triage_results"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_triage_results")),
    )
    op.create_index(
        "ix_triage_results_case_id_created_at",
        "triage_results",
        ["case_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_triage_results_case_id_created_at", table_name="triage_results")
    op.drop_table("triage_results")
    op.drop_index(op.f("ix_case_attachments_case_id"), table_name="case_attachments")
    op.drop_table("case_attachments")
    op.drop_table("case_symptoms")
    op.drop_index(op.f("ix_diagnostic_cases_vehicle_id"), table_name="diagnostic_cases")
    op.drop_index("ix_diagnostic_cases_owner_user_id_created_at", table_name="diagnostic_cases")
    op.drop_table("diagnostic_cases")
