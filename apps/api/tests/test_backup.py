import base64
import io
import json
import os
import shutil
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from psycopg import sql
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.fixtures.seed import seed_synthetic_catalog
from app.fixtures.seed_services import seed_synthetic_services
from app.ops import backup
from tests.conftest import run_migration
from tests.helpers import db_session

KEY = os.urandom(32)


def _seal(data: bytes, key: bytes = KEY) -> bytes:
    out = io.BytesIO()
    backup.encrypt_stream(io.BytesIO(data), out, key)
    return out.getvalue()


def _open(data: bytes, key: bytes = KEY) -> bytes:
    return b"".join(backup.decrypt_stream(io.BytesIO(data), key))


@pytest.mark.parametrize("size", [0, 1, backup.CHUNK_SIZE, backup.CHUNK_SIZE * 2 + 17])
def test_encryption_round_trip(size: int) -> None:
    data = os.urandom(size)
    sealed = _seal(data)
    assert sealed.startswith(backup.MAGIC)
    if size > 16:
        assert data[:16] not in sealed
    assert _open(sealed) == data


def test_tampered_or_truncated_backups_are_rejected() -> None:
    sealed = _seal(os.urandom(backup.CHUNK_SIZE + 100))
    tampered = bytearray(sealed)
    tampered[100] ^= 1
    first_frame_end = len(backup.MAGIC) + 8 + 4 + backup.CHUNK_SIZE + 16
    for broken in (bytes(tampered), sealed[:first_frame_end], sealed + b"x", b"PGDMP"):
        with pytest.raises(backup.BackupError):
            _open(broken)
    with pytest.raises(backup.BackupError, match="authentication"):
        _open(sealed, os.urandom(32))


def test_backup_key_validation() -> None:
    assert backup.load_key(base64.b64encode(KEY).decode()) == KEY
    for value in ("", "%%%", base64.b64encode(b"short").decode()):
        with pytest.raises(backup.BackupError):
            backup.load_key(value)


PG_BIN = os.environ.get("PG_BIN_DIR", "")
HAS_POSTGRES = bool(os.environ.get("TEST_DATABASE_URL")) and bool(
    shutil.which("pg_dump", path=PG_BIN or None)
)


@pytest.fixture
def source_db() -> Iterator[backup.Database]:
    url = make_url(os.environ["TEST_DATABASE_URL"])
    admin = backup.Database.from_url(url)
    db = admin.named(f"backup_src_{uuid.uuid4().hex[:12]}")
    backup._admin(admin, sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db.name)))
    engine = create_engine(url.set(database=db.name))
    try:
        run_migration(engine, "upgrade", "head")
        settings = Settings(_env_file=None, environment="test")
        with db_session(engine) as session:
            seed_synthetic_catalog(session, settings)
            seed_synthetic_services(session, settings)
        engine.dispose()
        yield db
    finally:
        engine.dispose()
        backup._admin(
            admin,
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(db.name)),
        )


@pytest.mark.skipif(not HAS_POSTGRES, reason="needs TEST_DATABASE_URL and pg_dump")
def test_restore_drill_preserves_integrity(source_db: backup.Database, tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        environment="test",
        postgres_host=source_db.host,
        postgres_port=source_db.port,
        postgres_user=source_db.user,
        postgres_password=SecretStr(source_db.password),
        postgres_db=source_db.name,
        backup_encryption_key=SecretStr(base64.b64encode(KEY).decode()),
        pg_bin_dir=PG_BIN,
    )
    output, report_path = tmp_path / "db.otobkp", tmp_path / "report.json"
    code = backup.main(["drill", "--output", str(output), "--report", str(report_path)], settings)
    assert code == 0
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["integrity_ok"] is True and report["mismatched_tables"] == []
    assert report["tables"] > 40 and report["rows"] > 0
    assert report["restore_seconds"] > 0
    assert b"PGDMP" not in output.read_bytes()

    target = source_db.named(f"backup_dst_{uuid.uuid4().hex[:12]}")
    backup._admin(source_db, sql.SQL("CREATE DATABASE {}").format(sql.Identifier(target.name)))
    try:
        args = ["restore", "--input", str(output), "--target-db", target.name]
        assert backup.main(args, settings) == 0
        assert backup.fingerprint(target) == backup.fingerprint(source_db)
        with target.connect() as connection:
            triggers = connection.execute(
                "SELECT count(*) FROM pg_trigger WHERE tgname = 'audit_logs_immutable'"
            ).fetchone()
        assert triggers == (1,)
    finally:
        backup._admin(
            source_db,
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(target.name)),
        )
