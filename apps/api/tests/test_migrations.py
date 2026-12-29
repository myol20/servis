import re
import uuid
from datetime import UTC, datetime

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, MetaData, Uuid, inspect, select

from app.models import (
    Base,
    Role,
    RoleName,
    VariantVerificationRequest,
    Vehicle,
    VehicleMileageEntry,
    VehicleVariant,
)
from app.models.vehicle import variant_identity
from tests.conftest import API_ROOT, run_migration
from tests.helpers import db_session

EXPECTED_TABLES = {
    "users",
    "roles",
    "user_roles",
    "vehicle_makes",
    "vehicle_models",
    "vehicle_variants",
    "vehicles",
    "service_companies",
    "service_branches",
    "mechanics",
    "branch_mechanics",
    "consents",
    "audit_logs",
    "password_reset_tokens",
    "auth_sessions",
    "vehicle_mileage_history",
    "maintenance_records",
    "variant_verification_requests",
    "diagnostic_cases",
    "case_symptoms",
    "case_attachments",
    "triage_results",
    "fault_knowledge",
    "fault_variant_scopes",
    "fault_symptom_links",
    "knowledge_sources",
    "knowledge_reviews",
    "knowledge_versions",
    "kb_releases",
    "diagnostic_suggestions",
    "service_specialties",
    "service_applications",
    "service_documents",
    "phone_verifications",
    "appointments",
    "mechanic_documents",
    "case_assignments",
    "case_shares",
    "case_messages",
    "repair_outcomes",
    "suggestion_feedback",
    "label_records",
    "mfa_credentials",
    "analytics_subjects",
    "analytics_events",
}


def _tables(engine: Engine) -> set[str]:
    inspector = inspect(engine)
    # Naming the schema keeps PostGIS tables from ``public`` out of the listing.
    schema = inspector.default_schema_name if engine.dialect.name == "postgresql" else None
    return set(inspector.get_table_names(schema=schema)) - {"alembic_version"}


def test_migration_upgrade_downgrade_upgrade(engine: Engine) -> None:
    run_migration(engine, "upgrade", "head")
    assert _tables(engine) == EXPECTED_TABLES

    run_migration(engine, "downgrade", "base")
    assert _tables(engine) == set()

    run_migration(engine, "upgrade", "head")
    assert _tables(engine) == EXPECTED_TABLES
    with db_session(engine) as db:
        assert set(db.scalars(select(Role.name))) == {role.value for role in RoleName}


def test_faz03_migration_backfills_existing_rows(engine: Engine) -> None:
    run_migration(engine, "upgrade", "0001_faz02")
    old = MetaData()
    old.reflect(engine)
    now = datetime.now(UTC)
    user_id, make_id, model_id, variant_id = (uuid.uuid4() for _ in range(4))
    known_id, unknown_id = uuid.uuid4(), uuid.uuid4()

    def insert(table: str, **values: object) -> None:
        target = old.tables[table]
        row = {
            key: value.hex
            if isinstance(value, uuid.UUID) and engine.dialect.name == "sqlite"
            else value
            for key, value in values.items()
        }
        with engine.begin() as connection:
            connection.execute(target.insert().values(**row))

    insert("users", id=user_id, name="S", email="s@example.com", password_hash="x", created_at=now)
    insert("vehicle_makes", id=make_id, name="Sentetik Marka A")
    insert("vehicle_models", id=model_id, make_id=make_id, name="Model 1")
    insert("vehicle_variants", id=variant_id, model_id=model_id, model_year=2020)
    insert(
        "vehicles",
        id=known_id,
        owner_user_id=user_id,
        variant_id=variant_id,
        mileage_km=100,
        created_at=now,
    )
    insert("vehicles", id=unknown_id, owner_user_id=user_id, created_at=now)

    run_migration(engine, "upgrade", "head")
    with db_session(engine) as db:
        variant = db.get(VehicleVariant, variant_id)
        assert variant is not None
        assert variant.identity_key == variant_identity({"model_year": 2020})
        statuses = dict(db.execute(select(Vehicle.id, Vehicle.variant_status)).all())
        assert statuses == {known_id: "verified", unknown_id: "pending"}
        assert db.scalars(select(VehicleMileageEntry.mileage_km)).one() == 100
        assert db.scalars(select(VariantVerificationRequest.vehicle_id)).one() == unknown_id
    run_migration(engine, "downgrade", "0001_faz02")


def test_models_match_migrations(migrated_engine: Engine) -> None:
    with migrated_engine.connect() as connection:
        context = MigrationContext.configure(
            connection,
            opts={
                "compare_type": True,
                # Ignore tables owned by extensions such as PostGIS.
                "include_object": lambda obj, name, type_, reflected, compare_to: (
                    not (type_ == "table" and name == "spatial_ref_sys")
                ),
            },
        )
        assert compare_metadata(context, Base.metadata) == []


def test_application_queries_use_sqlalchemy_expressions() -> None:
    raw_sql = re.compile(r"\btext\(|exec_driver_sql|\.execute\(\s*f?[\"']")
    allowed = {
        API_ROOT / "app" / "repositories" / "health.py",  # constant SELECT 1 ping
        API_ROOT / "app" / "ops" / "backup.py",  # constant or psycopg.sql-composed statements
    }
    for path in (API_ROOT / "app").rglob("*.py"):
        if path not in allowed:
            assert not raw_sql.search(path.read_text(encoding="utf-8")), path


def test_all_primary_keys_are_uuid() -> None:
    for table in Base.metadata.sorted_tables:
        [column] = table.primary_key.columns
        assert column.name == "id"
        assert isinstance(column.type, Uuid), table.name
