import base64
import os
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateSchema, DropSchema

from alembic import command
from app.core.config import Settings
from app.main import create_app

API_ROOT = Path(__file__).resolve().parents[1]


def alembic_config() -> Config:
    config = Config(str(API_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(API_ROOT / "alembic"))
    return config


def run_migration(engine: Engine, direction: str, target: str) -> None:
    config = alembic_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        getattr(command, direction)(config, target)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        attachment_storage_dir=str(tmp_path / "uploads"),
        service_document_storage_dir=str(tmp_path / "documents"),
        attachment_max_bytes=64 * 1024,
        app_version="0.1.0-test",
        environment="test",
        argon2_time_cost=1,
        argon2_memory_cost=8,
        argon2_parallelism=1,
        register_max_per_ip=100,
        # Feature suites act as staff directly; tests/test_security.py enables enforcement.
        mfa_enforced=False,
        vehicle_data_encryption_key=SecretStr(base64.b64encode(os.urandom(32)).decode()),
    )


@pytest.fixture
def engine() -> Iterator[Engine]:
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        # Each test gets its own schema so an existing database is never modified.
        schema = f"test_{uuid.uuid4().hex}"
        admin = create_engine(url)
        with admin.begin() as connection:
            # PostGIS lives in ``public`` so dropping a test schema never removes it.
            occupied = connection.exec_driver_sql(
                "SELECT to_regclass('public.alembic_version') IS NOT NULL"
            ).scalar()
            if occupied:
                pytest.fail("TEST_DATABASE_URL must point to a database without app tables")
            connection.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS postgis SCHEMA public")
            connection.execute(CreateSchema(schema))
        db_engine = create_engine(
            url,
            hide_parameters=True,
            connect_args={"options": f"-csearch_path={schema},public"},
        )
        try:
            yield db_engine
        finally:
            db_engine.dispose()
            with admin.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))
            admin.dispose()
        return

    db_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        hide_parameters=True,
    )

    @event.listens_for(db_engine, "connect")
    def _enable_foreign_keys(connection: Any, _: Any) -> None:
        connection.execute("PRAGMA foreign_keys=ON")

    yield db_engine
    db_engine.dispose()


@pytest.fixture
def migrated_engine(engine: Engine) -> Engine:
    run_migration(engine, "upgrade", "head")
    return engine


@pytest.fixture
def app(settings: Settings, engine: Engine) -> FastAPI:
    return create_app(settings, engine)


@pytest.fixture
def auth_app(app: FastAPI, migrated_engine: Engine) -> FastAPI:
    return app


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
