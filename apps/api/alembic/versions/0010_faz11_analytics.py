"""faz 11 pilot analytics

Revision ID: 0010_faz11
Revises: 0009_faz10
Create Date: 2026-12-29 23:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010_faz11"
down_revision: str | Sequence[str] | None = "0009_faz10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SUBJECTS = "analytics_subjects"
EVENTS = "analytics_events"
CONSENT_INDEX = "uq_consents_active_analytics"

VALUE_RANGES: dict[str, tuple[int, int] | None] = {
    "case_created": None,
    "appointment_requested": None,
    "appointment_confirmed": (0, 2_147_483_647),
    "appointment_rejected": (0, 2_147_483_647),
    "repair_outcome": (0, 1),
    "top3_result": (0, 1),
    "satisfaction": (1, 5),
    "routing_review": (0, 1),
    "triage_review": (0, 1),
}


def _value_check() -> str:
    clauses = []
    for kind, bounds in VALUE_RANGES.items():
        rule = (
            "value IS NULL"
            if bounds is None
            else f"value IS NOT NULL AND value BETWEEN {bounds[0]} AND {bounds[1]}"
        )
        clauses.append(f"(event_type = '{kind}' AND {rule})")
    return " OR ".join(clauses)


def _check(name: str, condition: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(condition, name=op.f(f"ck_{EVENTS}_{name}"))


def _common(table: str) -> list[sa.Column[object] | sa.PrimaryKeyConstraint]:
    return [
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
    ]


def _index(*columns: str) -> None:
    op.create_index(op.f(f"ix_{EVENTS}_{'_'.join(columns)}"), EVENTS, list(columns))


def upgrade() -> None:
    # No consent rows are created, so analytics stays off until a user grants it.
    active = sa.text("purpose = 'analytics' AND withdrawn_at IS NULL")
    op.create_index(
        CONSENT_INDEX,
        "consents",
        ["user_id"],
        unique=True,
        postgresql_where=active,
        sqlite_where=active,
    )
    op.create_table(
        SUBJECTS,
        sa.Column("consent_id", sa.Uuid(), nullable=False),
        sa.Column("subject_ref", sa.String(length=48), nullable=False),
        sa.Column("pseudonym_key", sa.LargeBinary(), nullable=False),
        *_common(SUBJECTS),
        sa.ForeignKeyConstraint(
            ["consent_id"],
            ["consents.id"],
            name=op.f(f"fk_{SUBJECTS}_consent_id_consents"),
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("consent_id", name=op.f(f"uq_{SUBJECTS}_consent_id")),
        sa.UniqueConstraint("subject_ref", name=op.f(f"uq_{SUBJECTS}_subject_ref")),
    )
    kinds = ", ".join(f"'{kind}'" for kind in VALUE_RANGES)
    op.create_table(
        EVENTS,
        sa.Column("subject_ref", sa.String(length=48), nullable=False),
        sa.Column("case_ref", sa.String(length=48), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("value", sa.Integer(), nullable=True),
        *_common(EVENTS),
        _check("event_type", f"event_type IN ({kinds})"),
        _check("value_range", _value_check()),
        _check("subject_ref_length", "length(subject_ref) = 40"),
        _check("case_ref_length", "length(case_ref) = 37"),
    )
    _index("subject_ref")
    _index("case_ref")
    _index("event_type", "created_at")


def downgrade() -> None:
    op.drop_table(EVENTS)
    op.drop_table(SUBJECTS)
    op.drop_index(CONSENT_INDEX, table_name="consents")
    consents = sa.table("consents", sa.column("purpose", sa.String()))
    op.execute(consents.delete().where(consents.c.purpose == "analytics"))
