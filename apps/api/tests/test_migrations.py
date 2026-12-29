import re

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, Uuid, inspect, select

from app.models import Base, Role, RoleName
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
}


def _tables(engine: Engine) -> set[str]:
    return set(inspect(engine).get_table_names()) - {"alembic_version"}


def test_migration_upgrade_downgrade_upgrade(engine: Engine) -> None:
    run_migration(engine, "upgrade", "head")
    assert _tables(engine) == EXPECTED_TABLES

    run_migration(engine, "downgrade", "base")
    assert _tables(engine) == set()

    run_migration(engine, "upgrade", "head")
    assert _tables(engine) == EXPECTED_TABLES
    with db_session(engine) as db:
        assert set(db.scalars(select(Role.name))) == {role.value for role in RoleName}


def test_models_match_migrations(migrated_engine: Engine) -> None:
    with migrated_engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, Base.metadata) == []


def test_application_queries_use_sqlalchemy_expressions() -> None:
    raw_sql = re.compile(r"\btext\(|exec_driver_sql|\.execute\(\s*f?[\"']")
    allowed = {API_ROOT / "app" / "repositories" / "health.py"}  # constant SELECT 1 ping
    for path in (API_ROOT / "app").rglob("*.py"):
        if path not in allowed:
            assert not raw_sql.search(path.read_text(encoding="utf-8")), path


def test_all_primary_keys_are_uuid() -> None:
    for table in Base.metadata.sorted_tables:
        [column] = table.primary_key.columns
        assert column.name == "id"
        assert isinstance(column.type, Uuid), table.name
