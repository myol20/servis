"""Encrypted ``pg_dump`` backups and restore drills.

Plaintext never touches the disk: ``pg_dump`` output is encrypted while streaming and
decrypted straight into ``pg_restore``.
"""

import argparse
import base64
import binascii
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Iterator
from contextlib import suppress
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Any

import psycopg
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from psycopg import sql
from sqlalchemy.engine import URL

from app.core.config import Settings, get_settings

MAGIC = b"OTOBKP01"
CHUNK_SIZE = 1024 * 1024
_PREFIX_SIZE = 8
_TAG_SIZE = 16
_FINAL = 0x80000000
_SKIPPED_TABLES = frozenset({"spatial_ref_sys"})


class BackupError(Exception):
    """Backup or restore failed; messages carry no credentials or row data."""


def load_key(encoded: str) -> bytes:
    try:
        key = base64.b64decode(encoded.strip(), validate=True)
    except (binascii.Error, ValueError):
        raise BackupError("BACKUP_ENCRYPTION_KEY must be valid base64") from None
    if len(key) != 32:
        raise BackupError("BACKUP_ENCRYPTION_KEY must decode to 32 bytes")
    return key


def _read_full(stream: IO[bytes], size: int) -> bytes:
    buffer = bytearray()
    while len(buffer) < size:
        part = stream.read(size - len(buffer))
        if not part:
            break
        buffer.extend(part)
    return bytes(buffer)


def _nonce(prefix: bytes, index: int) -> bytes:
    return prefix + struct.pack(">I", index)


def _aad(header: bytes, index: int, final: bool) -> bytes:
    return header + struct.pack(">IB", index, int(final))


def encrypt_stream(source: IO[bytes], target: IO[bytes], key: bytes) -> None:
    aead = AESGCM(key)
    prefix = os.urandom(_PREFIX_SIZE)
    header = MAGIC + prefix
    target.write(header)
    index = 0
    current = _read_full(source, CHUNK_SIZE)
    while True:
        following = _read_full(source, CHUNK_SIZE) if len(current) == CHUNK_SIZE else b""
        final = not following
        sealed = aead.encrypt(_nonce(prefix, index), current, _aad(header, index, final))
        target.write(struct.pack(">I", len(sealed) | (_FINAL if final else 0)) + sealed)
        if final:
            return
        current = following
        index += 1


def decrypt_stream(source: IO[bytes], key: bytes) -> Iterator[bytes]:
    aead = AESGCM(key)
    header = _read_full(source, len(MAGIC) + _PREFIX_SIZE)
    if len(header) != len(MAGIC) + _PREFIX_SIZE or not header.startswith(MAGIC):
        raise BackupError("not an encrypted backup file")
    prefix = header[len(MAGIC) :]
    index = 0
    while True:
        frame = _read_full(source, 4)
        if len(frame) != 4:
            raise BackupError("backup file is truncated")
        (word,) = struct.unpack(">I", frame)
        final = bool(word & _FINAL)
        size = word & ~_FINAL
        if not _TAG_SIZE <= size <= CHUNK_SIZE + _TAG_SIZE:
            raise BackupError("backup file is corrupted")
        sealed = _read_full(source, size)
        if len(sealed) != size:
            raise BackupError("backup file is truncated")
        try:
            plain = aead.decrypt(_nonce(prefix, index), sealed, _aad(header, index, final))
        except InvalidTag:
            raise BackupError("backup authentication failed") from None
        yield plain
        if final:
            if source.read(1):
                raise BackupError("unexpected data after the end of the backup")
            return
        index += 1


@dataclass(frozen=True)
class Database:
    host: str
    port: int
    user: str
    password: str
    name: str

    @classmethod
    def from_url(cls, url: URL) -> "Database":
        return cls(
            url.host or "localhost",
            url.port or 5432,
            url.username or "",
            url.password or "",
            url.database or "",
        )

    def named(self, name: str) -> "Database":
        return Database(self.host, self.port, self.user, self.password, name)

    def connect(self, *, autocommit: bool = False) -> psycopg.Connection[Any]:
        return psycopg.connect(
            host=self.host,
            port=self.port,
            user=self.user,
            password=self.password or None,
            dbname=self.name,
            autocommit=autocommit,
        )

    def env(self) -> dict[str, str]:
        env = {
            **os.environ,
            "PGHOST": self.host,
            "PGPORT": str(self.port),
            "PGUSER": self.user,
            "PGDATABASE": self.name,
        }
        if self.password:
            env["PGPASSWORD"] = self.password
        return env


def _binary(name: str, bin_dir: str) -> str:
    found = shutil.which(name, path=bin_dir or None)
    if found is None:
        raise BackupError(f"{name} was not found; set PG_BIN_DIR")
    return found


def create_backup(db: Database, output: Path, key: bytes, bin_dir: str = "") -> None:
    command = [_binary("pg_dump", bin_dir), "--format=custom", "--no-owner", "--no-privileges"]
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(f"{output.name}.partial")
    fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as target, tempfile.TemporaryFile() as errors:
            process = subprocess.Popen(  # noqa: S603 - fixed argument list
                command, stdout=subprocess.PIPE, stderr=errors, env=db.env()
            )
            try:
                if process.stdout is None:
                    raise BackupError("pg_dump produced no output stream")
                encrypt_stream(process.stdout, target, key)
            finally:
                if process.stdout is not None:
                    process.stdout.close()
                code = process.wait()
            if code != 0:
                raise BackupError(f"pg_dump failed with exit code {code}")
        partial.replace(output)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise


def verify_backup(path: Path, key: bytes) -> int:
    total = 0
    with path.open("rb") as source:
        for chunk in decrypt_stream(source, key):
            total += len(chunk)
    return total


def restore_backup(path: Path, db: Database, key: bytes, bin_dir: str = "") -> None:
    # Authenticate the whole file before any data reaches the target database.
    verify_backup(path, key)
    command = [
        _binary("pg_restore", bin_dir),
        "--no-owner",
        "--no-privileges",
        "--exit-on-error",
        "--single-transaction",
        f"--dbname={db.name}",
    ]
    with path.open("rb") as source, tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(  # noqa: S603 - fixed argument list
            command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errors, env=db.env()
        )
        try:
            if process.stdin is None:
                raise BackupError("pg_restore accepted no input stream")
            try:
                for chunk in decrypt_stream(source, key):
                    process.stdin.write(chunk)
            except BrokenPipeError:
                pass
            except OSError:
                if process.poll() is None:
                    raise
        finally:
            if process.stdin is not None:
                with suppress(OSError):
                    process.stdin.close()
            code = process.wait()
        if code != 0:
            raise BackupError(f"pg_restore failed with exit code {code}")


def fingerprint(db: Database) -> dict[str, dict[str, Any]]:
    """Row count and content digest of every application table."""
    result: dict[str, dict[str, Any]] = {}
    with db.connect() as connection:
        connection.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        connection.execute("SET TIME ZONE 'UTC'")
        tables = [
            row[0]
            for row in connection.execute(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"
            )
            if row[0] not in _SKIPPED_TABLES
        ]
        for table in tables:
            query = sql.SQL("SELECT t::text FROM {} AS t ORDER BY t::text").format(
                sql.Identifier("public", table)
            )
            digest = hashlib.sha256()
            count = 0
            for (row,) in connection.execute(query):
                digest.update(row.encode())
                digest.update(b"\n")
                count += 1
            result[table] = {"rows": count, "sha256": digest.hexdigest()}
    return result


def _admin(db: Database, statement: sql.Composed) -> None:
    with db.named("postgres").connect(autocommit=True) as connection:
        connection.execute(statement)


@dataclass(frozen=True)
class DrillReport:
    started_at: str
    backup_file: str
    backup_bytes: int
    backup_seconds: float
    restore_seconds: float
    verify_seconds: float
    tables: int
    rows: int
    integrity_ok: bool
    mismatched_tables: list[str]


def run_drill(db: Database, output: Path, key: bytes, bin_dir: str = "") -> DrillReport:
    """Back up ``db``, restore into a scratch database and compare contents."""
    started_at = datetime.now(UTC).isoformat()
    before = fingerprint(db)
    clock = time.perf_counter()
    create_backup(db, output, key, bin_dir)
    backup_seconds = time.perf_counter() - clock

    scratch = db.named(f"restore_drill_{uuid.uuid4().hex[:12]}")
    _admin(db, sql.SQL("CREATE DATABASE {}").format(sql.Identifier(scratch.name)))
    try:
        clock = time.perf_counter()
        restore_backup(output, scratch, key, bin_dir)
        restore_seconds = time.perf_counter() - clock
        clock = time.perf_counter()
        after = fingerprint(scratch)
        verify_seconds = time.perf_counter() - clock
    finally:
        _admin(
            db,
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(scratch.name)),
        )

    mismatched = sorted(t for t in before.keys() | after.keys() if before.get(t) != after.get(t))
    return DrillReport(
        started_at=started_at,
        backup_file=output.name,
        backup_bytes=output.stat().st_size,
        backup_seconds=round(backup_seconds, 3),
        restore_seconds=round(restore_seconds, 3),
        verify_seconds=round(verify_seconds, 3),
        tables=len(before),
        rows=sum(int(item["rows"]) for item in before.values()),
        integrity_ok=not mismatched,
        mismatched_tables=mismatched,
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.ops.backup")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("create", "drill"):
        sub = commands.add_parser(name)
        sub.add_argument("--output", type=Path, required=True)
        if name == "drill":
            sub.add_argument("--report", type=Path)
    verify = commands.add_parser("verify")
    verify.add_argument("--input", type=Path, required=True)
    restore = commands.add_parser("restore")
    restore.add_argument("--input", type=Path, required=True)
    restore.add_argument("--target-db", required=True, help="Existing, empty target database")
    return parser


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    args = _parser().parse_args(argv)
    settings = settings or get_settings()
    try:
        key = load_key(settings.backup_encryption_key.get_secret_value())
        db = Database.from_url(settings.database_url)
        if args.command == "create":
            create_backup(db, args.output, key, settings.pg_bin_dir)
            print(
                json.dumps({"backup_file": args.output.name, "bytes": args.output.stat().st_size})
            )
        elif args.command == "verify":
            print(json.dumps({"verified": True, "plaintext_bytes": verify_backup(args.input, key)}))
        elif args.command == "restore":
            clock = time.perf_counter()
            restore_backup(args.input, db.named(args.target_db), key, settings.pg_bin_dir)
            print(
                json.dumps(
                    {"restored": args.target_db, "seconds": round(time.perf_counter() - clock, 3)}
                )
            )
        else:
            report = run_drill(db, args.output, key, settings.pg_bin_dir)
            rendered = json.dumps(asdict(report), indent=2)
            if args.report:
                args.report.parent.mkdir(parents=True, exist_ok=True)
                args.report.write_text(rendered + "\n", encoding="utf-8")
            print(rendered)
            return 0 if report.integrity_ok else 2
    except (BackupError, OSError, psycopg.Error) as exc:
        message = str(exc) if isinstance(exc, BackupError) else type(exc).__name__
        print(f"backup error: {message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
