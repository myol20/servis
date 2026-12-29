"""faz 10 security and privacy

Revision ID: 0009_faz10
Revises: 0008_faz09
Create Date: 2026-12-29 22:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0009_faz10"
down_revision: str | Sequence[str] | None = "0008_faz09"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AUDIT = "audit_logs"
MFA = "mfa_credentials"


def _time(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=True)


def _guard_audit() -> None:
    dialect = op.get_context().dialect.name
    if dialect == "postgresql":
        op.execute(
            "CREATE FUNCTION audit_reject_change() RETURNS trigger LANGUAGE plpgsql AS $$ "
            "BEGIN RAISE EXCEPTION 'audit_logs records are immutable' "
            "USING ERRCODE = 'integrity_constraint_violation'; END; $$"
        )
        op.execute(
            f"CREATE TRIGGER audit_logs_immutable BEFORE UPDATE OR DELETE ON {AUDIT} "
            "FOR EACH ROW EXECUTE FUNCTION audit_reject_change()"
        )
        op.execute(
            f"CREATE TRIGGER audit_logs_no_truncate BEFORE TRUNCATE ON {AUDIT} "
            "FOR EACH STATEMENT EXECUTE FUNCTION audit_reject_change()"
        )
    elif dialect == "sqlite":
        for action in ("UPDATE", "DELETE"):
            op.execute(
                f"CREATE TRIGGER audit_logs_no_{action.lower()} BEFORE {action} ON {AUDIT} "
                "BEGIN SELECT RAISE(ABORT, 'audit_logs records are immutable'); END"
            )


def _unguard_audit() -> None:
    dialect = op.get_context().dialect.name
    if dialect == "postgresql":
        op.execute(f"DROP TRIGGER audit_logs_no_truncate ON {AUDIT}")
        op.execute(f"DROP TRIGGER audit_logs_immutable ON {AUDIT}")
        op.execute("DROP FUNCTION audit_reject_change()")
    elif dialect == "sqlite":
        op.execute("DROP TRIGGER audit_logs_no_update")
        op.execute("DROP TRIGGER audit_logs_no_delete")


def upgrade() -> None:
    op.add_column("users", _time("deleted_at"))
    op.add_column("auth_sessions", _time("mfa_verified_at"))
    json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
    op.create_table(
        MFA,
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("secret_encrypted", sa.LargeBinary(), nullable=False),
        _time("confirmed_at"),
        sa.Column("last_used_step", sa.BigInteger(), nullable=True),
        sa.Column("recovery_code_hashes", json_type, nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_mfa_credentials_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_mfa_credentials")),
        sa.UniqueConstraint("user_id", name=op.f("uq_mfa_credentials_user_id")),
    )
    _guard_audit()


def downgrade() -> None:
    _unguard_audit()
    op.drop_table(MFA)
    op.drop_column("auth_sessions", "mfa_verified_at")
    op.drop_column("users", "deleted_at")
