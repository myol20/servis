"""faz 05 knowledge base

Revision ID: 0004_faz05
Revises: 0003_faz04
Create Date: 2026-12-29 17:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004_faz05"
down_revision: str | Sequence[str] | None = "0003_faz04"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

IMMUTABLE_TABLES = ("knowledge_versions", "kb_releases")

INDEXES: dict[str, tuple[str, ...]] = {
    "fault_knowledge": ("created_by_user_id",),
    "fault_variant_scopes": ("fault_id", "make_id", "model_id", "variant_id"),
    "fault_symptom_links": (),
    "knowledge_sources": ("fault_id",),
    "knowledge_reviews": ("reviewer_user_id",),
    "knowledge_versions": ("review_id", "approved_by_user_id", "published_by_user_id"),
    "kb_releases": ("knowledge_version_id", "released_by_user_id"),
}


def _json(name: str) -> sa.Column[object]:
    kind = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
    return sa.Column(name, kind, nullable=False)


def _timestamp(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _uuid(name: str, nullable: bool = False) -> sa.Column[object]:
    return sa.Column(name, sa.Uuid(), nullable=nullable)


def _str(name: str, length: int, nullable: bool = False) -> sa.Column[object]:
    return sa.Column(name, sa.String(length=length), nullable=nullable)


def _int(name: str, nullable: bool = True) -> sa.Column[object]:
    return sa.Column(name, sa.Integer(), nullable=nullable)


def _text(name: str, nullable: bool = False) -> sa.Column[object]:
    return sa.Column(name, sa.Text(), nullable=nullable)


def _flag(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.Boolean(), server_default=sa.false(), nullable=False)


def _fk(
    table: str, column: str, target: str, ondelete: str = "RESTRICT"
) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column],
        [f"{target}.id"],
        name=op.f(f"fk_{table}_{column}_{target}"),
        ondelete=ondelete,
    )


def _check(table: str, name: str, condition: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(condition, name=op.f(f"ck_{table}_{name}"))


def _create(table: str, *items: sa.schema.SchemaItem) -> None:
    op.create_table(
        table,
        *items,
        _uuid("id"),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
    )
    for column in INDEXES[table]:
        op.create_index(op.f(f"ix_{table}_{column}"), table, [column], unique=False)


def _guard_immutable() -> None:
    dialect = op.get_context().dialect.name
    if dialect == "postgresql":
        op.execute(
            "CREATE FUNCTION kb_reject_change() RETURNS trigger LANGUAGE plpgsql AS $$ "
            "BEGIN RAISE EXCEPTION '% records are immutable', TG_TABLE_NAME "
            "USING ERRCODE = 'integrity_constraint_violation'; END; $$"
        )
        for table in IMMUTABLE_TABLES:
            op.execute(
                f"CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table} "
                "FOR EACH ROW EXECUTE FUNCTION kb_reject_change()"
            )
    elif dialect == "sqlite":
        for table in IMMUTABLE_TABLES:
            for action in ("UPDATE", "DELETE"):
                op.execute(
                    f"CREATE TRIGGER {table}_no_{action.lower()} BEFORE {action} ON {table} "
                    f"BEGIN SELECT RAISE(ABORT, '{table} records are immutable'); END"
                )


def upgrade() -> None:
    t = "fault_knowledge"
    _create(
        t,
        _str("title", 200),
        _text("description"),
        _str("severity", 16),
        _json("verification_steps"),
        _json("safe_user_actions"),
        _json("professional_actions"),
        sa.Column("review_status", sa.String(length=16), server_default="draft", nullable=False),
        _str("evidence_level", 16, nullable=True),
        _int("mileage_min_km"),
        _int("mileage_max_km"),
        _json("fault_codes"),
        _json("warning_lights"),
        _flag("is_synthetic"),
        sa.Column("revision", sa.Integer(), server_default="1", nullable=False),
        _int("active_revision"),
        _uuid("created_by_user_id"),
        _json("contributor_user_ids"),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        _timestamp("updated_at"),
        _timestamp("created_at"),
        _check(t, "severity", "severity IN ('low', 'medium', 'high', 'critical')"),
        _check(
            t,
            "review_status",
            "review_status IN ('draft', 'in_review', 'approved', 'published', 'deprecated')",
        ),
        _check(t, "evidence_level", "evidence_level IN ('low', 'medium', 'high')"),
        _check(t, "revision_positive", "revision >= 1"),
        _check(
            t,
            "mileage_range",
            "(mileage_min_km IS NULL OR mileage_min_km >= 0) "
            "AND (mileage_max_km IS NULL OR mileage_max_km >= 0) "
            "AND (mileage_min_km IS NULL OR mileage_max_km IS NULL "
            "OR mileage_min_km <= mileage_max_km)",
        ),
        _fk(t, "created_by_user_id", "users"),
    )
    op.create_index(
        "ix_fault_knowledge_review_status_updated_at",
        t,
        ["review_status", "updated_at"],
        unique=False,
    )

    t = "fault_variant_scopes"
    _create(
        t,
        _uuid("fault_id"),
        _uuid("make_id"),
        _uuid("model_id"),
        _uuid("variant_id", nullable=True),
        _int("year_from"),
        _int("year_to"),
        _str("generation", 100, nullable=True),
        _str("body_type", 50, nullable=True),
        _str("engine_code", 50, nullable=True),
        _int("engine_displacement"),
        _str("fuel_type", 32, nullable=True),
        _str("transmission", 32, nullable=True),
        _str("market", 50, nullable=True),
        _timestamp("created_at"),
        _check(
            t,
            "year_range",
            "(year_from IS NULL OR year_from BETWEEN 1886 AND 2100) "
            "AND (year_to IS NULL OR year_to BETWEEN 1886 AND 2100) "
            "AND (year_from IS NULL OR year_to IS NULL OR year_from <= year_to)",
        ),
        _check(
            t,
            "engine_displacement_positive",
            "engine_displacement IS NULL OR engine_displacement > 0",
        ),
        _fk(t, "fault_id", "fault_knowledge", "CASCADE"),
        _fk(t, "make_id", "vehicle_makes"),
        _fk(t, "model_id", "vehicle_models"),
        _fk(t, "variant_id", "vehicle_variants"),
    )

    t = "fault_symptom_links"
    _create(
        t,
        _uuid("fault_id"),
        _str("symptom_code", 64),
        _flag("is_primary"),
        _json("conditions_json"),
        _timestamp("created_at"),
        _fk(t, "fault_id", "fault_knowledge", "CASCADE"),
        sa.UniqueConstraint("fault_id", "symptom_code", name=op.f(f"uq_{t}_fault_id")),
    )

    t = "knowledge_sources"
    _create(
        t,
        _uuid("fault_id"),
        _str("source_name", 200),
        _str("source_type", 32),
        _str("source_url", 1000, nullable=True),
        _str("document_reference", 200, nullable=True),
        sa.Column("published_at", sa.Date(), nullable=False),
        sa.Column("accessed_at", sa.Date(), nullable=False),
        _text("license_notes"),
        _text("usage_scope"),
        _flag("market_match_verified"),
        _timestamp("created_at"),
        _check(
            t,
            "source_type",
            "source_type IN ('manufacturer_bulletin', 'licensed_provider', 'service_record', "
            "'public_foreign', 'forum_or_social', 'synthetic')",
        ),
        _check(t, "license_notes_required", "length(trim(license_notes)) > 0"),
        _check(t, "reference_required", "source_url IS NOT NULL OR document_reference IS NOT NULL"),
        _check(t, "accessed_after_published", "accessed_at >= published_at"),
        _fk(t, "fault_id", "fault_knowledge", "CASCADE"),
    )

    t = "knowledge_reviews"
    _create(
        t,
        _uuid("fault_id"),
        _int("revision", nullable=False),
        _uuid("reviewer_user_id"),
        _str("decision", 32),
        _text("notes", nullable=True),
        _str("content_hash", 64),
        _timestamp("reviewed_at"),
        _check(t, "decision", "decision IN ('approved', 'changes_requested')"),
        _fk(t, "fault_id", "fault_knowledge", "CASCADE"),
        _fk(t, "reviewer_user_id", "users"),
    )
    op.create_index(
        "ix_knowledge_reviews_fault_id_revision", t, ["fault_id", "revision"], unique=False
    )

    t = "knowledge_versions"
    _create(
        t,
        _uuid("fault_id"),
        _int("revision", nullable=False),
        _json("content_json"),
        _str("content_hash", 64),
        _uuid("review_id"),
        _uuid("approved_by_user_id"),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=False),
        _uuid("published_by_user_id"),
        _timestamp("published_at"),
        _fk(t, "fault_id", "fault_knowledge"),
        _fk(t, "review_id", "knowledge_reviews"),
        _fk(t, "approved_by_user_id", "users"),
        _fk(t, "published_by_user_id", "users"),
        sa.UniqueConstraint("fault_id", "revision", name=op.f(f"uq_{t}_fault_id")),
    )

    t = "kb_releases"
    _create(
        t,
        _int("sequence", nullable=False),
        _str("kb_version", 32),
        _str("action", 16),
        _uuid("knowledge_version_id"),
        _uuid("released_by_user_id"),
        _text("notes", nullable=True),
        _timestamp("created_at"),
        _check(t, "action", "action IN ('publish', 'deprecate')"),
        _check(t, "sequence_positive", "sequence >= 1"),
        _fk(t, "knowledge_version_id", "knowledge_versions"),
        _fk(t, "released_by_user_id", "users"),
        sa.UniqueConstraint("sequence", name=op.f(f"uq_{t}_sequence")),
        sa.UniqueConstraint("kb_version", name=op.f(f"uq_{t}_kb_version")),
    )

    _guard_immutable()


def downgrade() -> None:
    dialect = op.get_context().dialect.name
    op.drop_table("kb_releases")
    op.drop_table("knowledge_versions")
    if dialect == "postgresql":
        op.execute("DROP FUNCTION kb_reject_change()")
    op.drop_table("knowledge_reviews")
    op.drop_table("knowledge_sources")
    op.drop_table("fault_symptom_links")
    op.drop_table("fault_variant_scopes")
    op.drop_table("fault_knowledge")
