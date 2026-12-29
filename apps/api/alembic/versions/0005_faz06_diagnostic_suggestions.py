"""faz 06 diagnostic suggestions

Revision ID: 0005_faz06
Revises: 0004_faz05
Create Date: 2026-12-29 18:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0005_faz06"
down_revision: str | Sequence[str] | None = "0004_faz05"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "diagnostic_suggestions"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("evaluation_id", sa.Uuid(), nullable=False),
        sa.Column("fault_id", sa.Uuid(), nullable=False),
        sa.Column("knowledge_version_id", sa.Uuid(), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("confidence_band", sa.String(length=16), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column(
            "why_matched",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("engine_version", sa.String(length=64), nullable=False),
        sa.Column("kb_version", sa.String(length=32), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "confidence_band IN ('low', 'medium', 'high')",
            name=op.f(f"ck_{TABLE}_confidence_band"),
        ),
        sa.CheckConstraint("rank >= 1", name=op.f(f"ck_{TABLE}_rank_positive")),
        sa.ForeignKeyConstraint(
            ["case_id"],
            ["diagnostic_cases.id"],
            name=op.f(f"fk_{TABLE}_case_id_diagnostic_cases"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["fault_id"],
            ["fault_knowledge.id"],
            name=op.f(f"fk_{TABLE}_fault_id_fault_knowledge"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_version_id"],
            ["knowledge_versions.id"],
            name=op.f(f"fk_{TABLE}_knowledge_version_id_knowledge_versions"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{TABLE}")),
        sa.UniqueConstraint("evaluation_id", "rank", name=op.f(f"uq_{TABLE}_evaluation_id")),
    )
    op.create_index(f"ix_{TABLE}_case_id_created_at", TABLE, ["case_id", "created_at"])
    op.create_index(op.f(f"ix_{TABLE}_fault_id"), TABLE, ["fault_id"])
    op.create_index(op.f(f"ix_{TABLE}_knowledge_version_id"), TABLE, ["knowledge_version_id"])


def downgrade() -> None:
    op.drop_index(op.f(f"ix_{TABLE}_knowledge_version_id"), table_name=TABLE)
    op.drop_index(op.f(f"ix_{TABLE}_fault_id"), table_name=TABLE)
    op.drop_index(f"ix_{TABLE}_case_id_created_at", table_name=TABLE)
    op.drop_table(TABLE)
