"""maintenance record link to a knowledge base fault

Revision ID: 0011_maintenance_fault
Revises: 0010_faz11
Create Date: 2026-12-30 10:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011_maintenance_fault"
down_revision: str | Sequence[str] | None = "0010_faz11"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "maintenance_records"
FOREIGN_KEY = "fk_maintenance_records_fault_id_fault_knowledge"
INDEX = "ix_maintenance_records_fault_id"


def upgrade() -> None:
    # Existing records stay unlinked; nothing is inferred from their notes.
    with op.batch_alter_table(TABLE) as batch:
        batch.add_column(sa.Column("fault_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key(
            op.f(FOREIGN_KEY), "fault_knowledge", ["fault_id"], ["id"], ondelete="RESTRICT"
        )
        batch.create_index(op.f(INDEX), ["fault_id"])


def downgrade() -> None:
    with op.batch_alter_table(TABLE) as batch:
        batch.drop_index(op.f(INDEX))
        batch.drop_constraint(op.f(FOREIGN_KEY), type_="foreignkey")
        batch.drop_column("fault_id")
