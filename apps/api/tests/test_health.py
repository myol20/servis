from fastapi.testclient import TestClient
from sqlalchemy import Engine, event

from app.core.config import Settings
from app.core.db import build_engine
from app.main import create_app


def test_health_ok_and_queries_database(client: TestClient, engine: Engine) -> None:
    statements: list[str] = []

    def record(*args: object) -> None:
        statements.append(str(args[2]))

    event.listen(engine, "before_cursor_execute", record)
    try:
        response = client.get("/api/v1/health")
    finally:
        event.remove(engine, "before_cursor_execute", record)

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0-test", "db": "ok"}
    assert statements == ["SELECT 1"]


def test_health_reports_unreachable_database() -> None:
    settings = Settings(
        _env_file=None,
        app_version="0.1.0-test",
        postgres_host="127.0.0.1",
        postgres_port=1,
        db_connect_timeout=1,
    )
    with TestClient(create_app(settings, build_engine(settings))) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "version": "0.1.0-test",
        "db": "unavailable",
    }
