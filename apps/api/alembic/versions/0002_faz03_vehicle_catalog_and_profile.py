"""faz 03 vehicle catalog and profile

Revision ID: 0002_faz03
Revises: 0001_faz02
Create Date: 2026-12-29 15:00:00

"""

import hashlib
import json
import unicodedata
import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_faz03"
down_revision: str | Sequence[str] | None = "0001_faz02"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

IDENTITY_FIELDS = (
    "model_year",
    "generation",
    "body_type",
    "engine_code",
    "engine_displacement",
    "fuel_type",
    "transmission",
    "market",
)


def _identity(row: sa.RowMapping) -> str:
    parts = []
    for field in IDENTITY_FIELDS:
        value = row[field]
        if isinstance(value, str):
            value = " ".join(unicodedata.normalize("NFKC", value).split()).casefold()
        parts.append(value)
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()


def _created_at() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def upgrade() -> None:
    bind = op.get_bind()

    op.add_column("vehicle_variants", sa.Column("body_type", sa.String(length=50), nullable=True))
    sqlite = bind.dialect.name == "sqlite"
    if sqlite:
        # SQLite cannot rebuild a referenced table while foreign keys are enforced.
        op.add_column(
            "vehicle_variants",
            sa.Column("identity_key", sa.String(length=64), server_default="", nullable=False),
        )
    else:
        op.add_column(
            "vehicle_variants", sa.Column("identity_key", sa.String(length=64), nullable=True)
        )
    variants = sa.table(
        "vehicle_variants",
        sa.column("id", sa.Uuid()),
        sa.column("identity_key", sa.String()),
        *(sa.column(field) for field in IDENTITY_FIELDS),
    )
    for row in bind.execute(sa.select(variants)).mappings().all():
        bind.execute(
            variants.update().where(variants.c.id == row["id"]).values(identity_key=_identity(row))
        )
    if not sqlite:
        op.alter_column(
            "vehicle_variants", "identity_key", existing_type=sa.String(length=64), nullable=False
        )
    op.create_index(
        "uq_vehicle_variants_identity",
        "vehicle_variants",
        ["model_id", "identity_key"],
        unique=True,
    )

    op.add_column(
        "vehicles",
        sa.Column("variant_status", sa.String(length=16), server_default="pending", nullable=False),
    )
    vehicles = sa.table(
        "vehicles",
        sa.column("id", sa.Uuid()),
        sa.column("owner_user_id", sa.Uuid()),
        sa.column("variant_id", sa.Uuid()),
        sa.column("variant_status", sa.String()),
        sa.column("mileage_km", sa.Integer()),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    bind.execute(
        vehicles.update()
        .where(vehicles.c.variant_id.is_not(None))
        .values(variant_status="verified")
    )
    with op.batch_alter_table("vehicles") as batch:
        batch.create_check_constraint(
            op.f("ck_vehicles_variant_status"),
            "variant_status IN ('verified', 'pending', 'rejected')",
        )
        batch.create_check_constraint(
            op.f("ck_vehicles_variant_status_matches_variant"),
            "(variant_status = 'verified' AND variant_id IS NOT NULL) "
            "OR (variant_status <> 'verified' AND variant_id IS NULL)",
        )

    history = op.create_table(
        "vehicle_mileage_history",
        sa.Column("vehicle_id", sa.Uuid(), nullable=False),
        sa.Column("mileage_km", sa.Integer(), nullable=False),
        sa.Column("previous_mileage_km", sa.Integer(), nullable=True),
        sa.Column("decrease_confirmed", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("recorded_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        _created_at(),
        sa.CheckConstraint(
            "mileage_km >= 0", name=op.f("ck_vehicle_mileage_history_mileage_km_non_negative")
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_user_id"],
            ["users.id"],
            name=op.f("fk_vehicle_mileage_history_recorded_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["vehicle_id"],
            ["vehicles.id"],
            name=op.f("fk_vehicle_mileage_history_vehicle_id_vehicles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vehicle_mileage_history")),
    )
    op.create_index(
        "ix_vehicle_mileage_history_vehicle_id_created_at",
        "vehicle_mileage_history",
        ["vehicle_id", "created_at"],
        unique=False,
    )
    existing = bind.execute(sa.select(vehicles).where(vehicles.c.mileage_km.is_not(None)))
    rows = [
        {
            "id": uuid.uuid4(),
            "vehicle_id": row["id"],
            "mileage_km": row["mileage_km"],
            "recorded_by_user_id": row["owner_user_id"],
            "created_at": row["created_at"],
        }
        for row in existing.mappings()
    ]
    if rows:
        op.bulk_insert(history, rows)

    op.create_table(
        "maintenance_records",
        sa.Column("vehicle_id", sa.Uuid(), nullable=False),
        sa.Column("performed_on", sa.Date(), nullable=False),
        sa.Column("mileage_km", sa.Integer(), nullable=True),
        sa.Column("maintenance_type", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        _created_at(),
        sa.CheckConstraint(
            "maintenance_type IN ('periodic', 'oil_change', 'brakes', 'tires', 'battery', "
            "'inspection', 'repair', 'other')",
            name=op.f("ck_maintenance_records_maintenance_type"),
        ),
        sa.CheckConstraint(
            "mileage_km IS NULL OR mileage_km >= 0",
            name=op.f("ck_maintenance_records_mileage_km_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["vehicle_id"],
            ["vehicles.id"],
            name=op.f("fk_maintenance_records_vehicle_id_vehicles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_maintenance_records")),
    )
    op.create_index(
        "ix_maintenance_records_vehicle_id_performed_on",
        "maintenance_records",
        ["vehicle_id", "performed_on"],
        unique=False,
    )

    requests = op.create_table(
        "variant_verification_requests",
        sa.Column("vehicle_id", sa.Uuid(), nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.String(length=16), nullable=False),
        sa.Column(
            "selection_json",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        _created_at(),
        sa.CheckConstraint(
            "reason IN ('unknown', 'not_listed', 'unsure')",
            name=op.f("ck_variant_verification_requests_reason"),
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'cancelled')",
            name=op.f("ck_variant_verification_requests_status"),
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            name=op.f("fk_variant_verification_requests_requested_by_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["vehicle_variants.id"],
            name=op.f("fk_variant_verification_requests_variant_id_vehicle_variants"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_user_id"],
            ["users.id"],
            name=op.f("fk_variant_verification_requests_reviewed_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["vehicle_id"],
            ["vehicles.id"],
            name=op.f("fk_variant_verification_requests_vehicle_id_vehicles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_variant_verification_requests")),
    )
    op.create_index(
        op.f("ix_variant_verification_requests_requested_by_user_id"),
        "variant_verification_requests",
        ["requested_by_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_variant_verification_requests_status_created_at",
        "variant_verification_requests",
        ["status", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_variant_verification_requests_vehicle_id"),
        "variant_verification_requests",
        ["vehicle_id"],
        unique=False,
    )
    pending = bind.execute(sa.select(vehicles).where(vehicles.c.variant_id.is_(None)))
    queue = [
        {
            "id": uuid.uuid4(),
            "vehicle_id": row["id"],
            "requested_by_user_id": row["owner_user_id"],
            "reason": "unknown",
            "selection_json": {},
        }
        for row in pending.mappings()
    ]
    if queue:
        op.bulk_insert(requests, queue)


def downgrade() -> None:
    op.drop_index(
        op.f("ix_variant_verification_requests_vehicle_id"),
        table_name="variant_verification_requests",
    )
    op.drop_index(
        "ix_variant_verification_requests_status_created_at",
        table_name="variant_verification_requests",
    )
    op.drop_index(
        op.f("ix_variant_verification_requests_requested_by_user_id"),
        table_name="variant_verification_requests",
    )
    op.drop_table("variant_verification_requests")
    op.drop_index(
        "ix_maintenance_records_vehicle_id_performed_on", table_name="maintenance_records"
    )
    op.drop_table("maintenance_records")
    op.drop_index(
        "ix_vehicle_mileage_history_vehicle_id_created_at", table_name="vehicle_mileage_history"
    )
    op.drop_table("vehicle_mileage_history")
    with op.batch_alter_table("vehicles") as batch:
        batch.drop_constraint(op.f("ck_vehicles_variant_status_matches_variant"), type_="check")
        batch.drop_constraint(op.f("ck_vehicles_variant_status"), type_="check")
        batch.drop_column("variant_status")
    op.drop_index("uq_vehicle_variants_identity", table_name="vehicle_variants")
    op.drop_column("vehicle_variants", "identity_key")
    op.drop_column("vehicle_variants", "body_type")
