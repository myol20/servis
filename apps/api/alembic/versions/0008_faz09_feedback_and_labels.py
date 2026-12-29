"""faz 09 feedback and labels

Revision ID: 0008_faz09
Revises: 0007_faz08
Create Date: 2026-12-29 21:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008_faz09"
down_revision: str | Sequence[str] | None = "0007_faz08"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FEEDBACK_AUTHORS = "('owner', 'mechanic')"
FEEDBACK_VERDICTS = "('accurate', 'inaccurate', 'unsure')"
LABEL_STATUSES = "('proposed', 'verified', 'disputed', 'rejected')"
LABELER_KINDS = "('mechanic', 'expert')"
VERIFICATION_METHODS = "('diagnostic_test', 'visual_inspection', 'part_replacement', 'road_test')"
ML_CONSENT_INDEX = "uq_consents_active_ml_training_data"


def _timestamp(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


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


def _index(table: str, *columns: str) -> None:
    op.create_index(op.f(f"ix_{table}_{'_'.join(columns)}"), table, list(columns))


def upgrade() -> None:
    # ``ml_training_data`` is a ``consents.purpose`` value. No rows are created here,
    # so the permission stays off for every user until they grant it.
    active_ml = sa.text("purpose = 'ml_training_data' AND withdrawn_at IS NULL")
    op.create_index(
        ML_CONSENT_INDEX,
        "consents",
        ["user_id"],
        unique=True,
        postgresql_where=active_ml,
        sqlite_where=active_ml,
    )

    table = "suggestion_feedback"
    op.create_table(
        table,
        _uuid("case_id"),
        _uuid("suggestion_id"),
        _uuid("author_user_id"),
        sa.Column("author_kind", sa.String(length=16), nullable=False),
        sa.Column("verdict", sa.String(length=16), nullable=False),
        _timestamp("updated_at"),
        _uuid("id"),
        _timestamp("created_at"),
        _check(table, "author_kind", f"author_kind IN {FEEDBACK_AUTHORS}"),
        _check(table, "verdict", f"verdict IN {FEEDBACK_VERDICTS}"),
        _fk(table, "case_id", "diagnostic_cases"),
        _fk(table, "suggestion_id", "diagnostic_suggestions"),
        _fk(table, "author_user_id", "users"),
        _pk(table),
        sa.UniqueConstraint(
            "suggestion_id", "author_user_id", name=op.f(f"uq_{table}_suggestion_id")
        ),
    )
    _index(table, "case_id")
    _index(table, "author_user_id")

    table = "label_records"
    op.create_table(
        table,
        _uuid("case_id"),
        _uuid("repair_outcome_id"),
        _uuid("confirmed_fault_id"),
        _uuid("knowledge_version_id"),
        _uuid("labeled_by_user_id"),
        sa.Column("labeler_kind", sa.String(length=16), nullable=False),
        sa.Column("verification_method", sa.String(length=32), nullable=False),
        sa.Column("label_status", sa.String(length=16), server_default="proposed", nullable=False),
        _uuid("reviewed_by_user_id", nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        _timestamp("updated_at"),
        _uuid("id"),
        _timestamp("created_at"),
        _check(table, "label_status", f"label_status IN {LABEL_STATUSES}"),
        _check(table, "labeler_kind", f"labeler_kind IN {LABELER_KINDS}"),
        _check(table, "verification_method", f"verification_method IN {VERIFICATION_METHODS}"),
        _check(
            table,
            "verified_needs_independent_review",
            "label_status <> 'verified' OR (reviewed_by_user_id IS NOT NULL "
            "AND reviewed_at IS NOT NULL AND reviewed_by_user_id <> labeled_by_user_id)",
        ),
        _check(
            table,
            "review_consistent",
            "(reviewed_by_user_id IS NULL AND reviewed_at IS NULL) "
            "OR (reviewed_by_user_id IS NOT NULL AND reviewed_at IS NOT NULL)",
        ),
        _fk(table, "case_id", "diagnostic_cases"),
        _fk(table, "repair_outcome_id", "repair_outcomes"),
        _fk(table, "confirmed_fault_id", "fault_knowledge", "RESTRICT"),
        _fk(table, "knowledge_version_id", "knowledge_versions", "RESTRICT"),
        _fk(table, "labeled_by_user_id", "users", "RESTRICT"),
        _fk(table, "reviewed_by_user_id", "users", "RESTRICT"),
        _pk(table),
    )
    for column in (
        "case_id",
        "repair_outcome_id",
        "confirmed_fault_id",
        "knowledge_version_id",
        "labeled_by_user_id",
        "reviewed_by_user_id",
    ):
        _index(table, column)
    _index(table, "label_status", "created_at")


def downgrade() -> None:
    op.drop_table("label_records")
    op.drop_table("suggestion_feedback")
    op.drop_index(ML_CONSENT_INDEX, table_name="consents")
    consents = sa.table("consents", sa.column("purpose", sa.String()))
    op.execute(consents.delete().where(consents.c.purpose == "ml_training_data"))
