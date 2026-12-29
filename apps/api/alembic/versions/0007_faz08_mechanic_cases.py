"""faz 08 mechanic cases

Revision ID: 0007_faz08
Revises: 0006_faz07
Create Date: 2026-12-29 20:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0007_faz08"
down_revision: str | Sequence[str] | None = "0006_faz07"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DOCUMENT_TYPES = "('identity', 'qualification', 'other')"
ASSIGNMENT_STATUSES = "('offered', 'accepted', 'declined', 'in_progress', 'completed', 'cancelled')"
SHARE_SCOPES = "('symptoms', 'attachments', 'vehicle', 'contact')"
MESSAGE_KINDS = "('message', 'question', 'offer')"


def _json() -> sa.types.TypeEngine[object]:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _timestamp(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _moment(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=True)


def _uuid(name: str, nullable: bool = False) -> sa.Column[object]:
    return sa.Column(name, sa.Uuid(), nullable=nullable)


def _fk(table: str, column: str, target: str, ondelete: str = "CASCADE") -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete=ondelete
    )


def _check(table: str, name: str, condition: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(condition, name=op.f(f"ck_{table}_{name}"))


def _pk(table: str) -> sa.PrimaryKeyConstraint:
    return sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}"))


def _unique(table: str, column: str) -> sa.UniqueConstraint:
    return sa.UniqueConstraint(column, name=op.f(f"uq_{table}_{column}"))


def _index(table: str, *columns: str) -> None:
    op.create_index(op.f(f"ix_{table}_{'_'.join(columns)}"), table, list(columns))


def upgrade() -> None:
    with op.batch_alter_table("mechanics") as batch:
        batch.add_column(sa.Column("specialties", _json(), nullable=True))
        batch.add_column(sa.Column("review_note", sa.Text(), nullable=True))
        batch.add_column(_uuid("reviewed_by_user_id", nullable=True))
        batch.add_column(_moment("reviewed_at"))
        batch.create_foreign_key(
            op.f("fk_mechanics_reviewed_by_user_id_users"),
            "users",
            ["reviewed_by_user_id"],
            ["id"],
            ondelete="SET NULL",
        )

    table = "mechanic_documents"
    op.create_table(
        table,
        _uuid("mechanic_id"),
        sa.Column("document_type", sa.String(length=32), nullable=False),
        sa.Column("storage_key", sa.String(length=128), nullable=False),
        sa.Column("media_type", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        _uuid("id"),
        _timestamp("created_at"),
        _check(table, "document_type", f"document_type IN {DOCUMENT_TYPES}"),
        _check(table, "size_bytes_positive", "size_bytes > 0"),
        _fk(table, "mechanic_id", "mechanics"),
        _pk(table),
        _unique(table, "storage_key"),
    )
    _index(table, "mechanic_id")

    table = "case_assignments"
    op.create_table(
        table,
        _uuid("case_id"),
        _uuid("mechanic_id"),
        _uuid("branch_id"),
        _uuid("appointment_id"),
        _uuid("assigned_by_user_id", nullable=True),
        sa.Column("status", sa.String(length=16), server_default="offered", nullable=False),
        _timestamp("assigned_at"),
        _moment("responded_at"),
        _timestamp("updated_at"),
        _uuid("id"),
        _check(table, "status", f"status IN {ASSIGNMENT_STATUSES}"),
        _fk(table, "case_id", "diagnostic_cases"),
        _fk(table, "mechanic_id", "mechanics"),
        _fk(table, "branch_id", "service_branches"),
        _fk(table, "appointment_id", "appointments"),
        _fk(table, "assigned_by_user_id", "users", "SET NULL"),
        _pk(table),
    )
    _index(table, "case_id")
    _index(table, "appointment_id")
    _index(table, "mechanic_id", "assigned_at")
    _index(table, "branch_id", "assigned_at")

    table = "case_shares"
    op.create_table(
        table,
        _uuid("assignment_id"),
        _uuid("case_id"),
        sa.Column("scope", sa.String(length=16), nullable=False),
        _uuid("consent_id"),
        _uuid("id"),
        _timestamp("created_at"),
        _check(table, "scope", f"scope IN {SHARE_SCOPES}"),
        _fk(table, "assignment_id", "case_assignments"),
        _fk(table, "case_id", "diagnostic_cases"),
        _fk(table, "consent_id", "consents"),
        _pk(table),
        _unique(table, "consent_id"),
    )
    _index(table, "case_id")
    _index(table, "assignment_id", "scope")

    table = "case_messages"
    op.create_table(
        table,
        _uuid("case_id"),
        _uuid("assignment_id"),
        _uuid("sender_user_id"),
        sa.Column("kind", sa.String(length=16), server_default="message", nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        _uuid("id"),
        _timestamp("created_at"),
        _check(table, "kind", f"kind IN {MESSAGE_KINDS}"),
        _fk(table, "case_id", "diagnostic_cases"),
        _fk(table, "assignment_id", "case_assignments"),
        _fk(table, "sender_user_id", "users"),
        _pk(table),
    )
    _index(table, "case_id")
    _index(table, "sender_user_id")
    _index(table, "assignment_id", "created_at")

    table = "repair_outcomes"
    op.create_table(
        table,
        _uuid("case_id"),
        _uuid("assignment_id"),
        _uuid("mechanic_id"),
        _uuid("confirmed_fault_id", nullable=True),
        sa.Column("confirmed_fault_title", sa.String(length=200), nullable=True),
        sa.Column("diagnosis_summary", sa.Text(), nullable=False),
        sa.Column("work_summary", sa.Text(), nullable=False),
        sa.Column("parts_json", _json(), nullable=False),
        sa.Column("resolved", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("customer_confirmed", sa.Boolean(), server_default=sa.false(), nullable=False),
        _moment("customer_confirmed_at"),
        _moment("customer_disputed_at"),
        _uuid("id"),
        _timestamp("created_at"),
        _check(
            table,
            "confirmation_consistent",
            "(customer_confirmed AND customer_confirmed_at IS NOT NULL) "
            "OR (NOT customer_confirmed AND customer_confirmed_at IS NULL)",
        ),
        _check(
            table,
            "single_customer_decision",
            "NOT (customer_confirmed AND customer_disputed_at IS NOT NULL)",
        ),
        _fk(table, "case_id", "diagnostic_cases"),
        _fk(table, "assignment_id", "case_assignments"),
        _fk(table, "mechanic_id", "mechanics"),
        _fk(table, "confirmed_fault_id", "fault_knowledge", "RESTRICT"),
        _pk(table),
        _unique(table, "assignment_id"),
    )
    _index(table, "case_id")
    _index(table, "mechanic_id")
    _index(table, "confirmed_fault_id")


def downgrade() -> None:
    for table in (
        "repair_outcomes",
        "case_messages",
        "case_shares",
        "case_assignments",
        "mechanic_documents",
    ):
        op.drop_table(table)
    with op.batch_alter_table("mechanics") as batch:
        batch.drop_constraint(op.f("fk_mechanics_reviewed_by_user_id_users"), type_="foreignkey")
        for column in ("reviewed_at", "reviewed_by_user_id", "review_note", "specialties"):
            batch.drop_column(column)
