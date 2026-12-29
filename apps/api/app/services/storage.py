"""Private object storage for case attachments."""

import hashlib
import os
import re
import uuid
from contextvars import ContextVar
from pathlib import Path
from typing import Protocol

from app.core.config import Settings
from app.services.malware import MalwareScanner, build_scanner

_KEY = re.compile(r"^[0-9a-f]{32}$")
# Remembers content already scanned in this request so ``put`` does not scan it twice.
_scanned: ContextVar[tuple[int, bytes] | None] = ContextVar("scanned_upload", default=None)


class StorageError(Exception):
    """The stored object could not be read or written."""


class AttachmentStorage(Protocol):
    def put(self, content: bytes) -> str: ...

    def get(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None: ...


class LocalAttachmentStorage:
    """Stores objects under random keys in a directory that is never served directly."""

    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    def _path(self, key: str) -> Path:
        if not _KEY.fullmatch(key):
            raise StorageError("invalid storage key")
        return self._root / key[:2] / key

    def put(self, content: bytes) -> str:
        key = uuid.uuid4().hex
        path = self._path(key)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(
                path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600
            )
            with os.fdopen(fd, "wb") as handle:
                handle.write(content)
        except OSError as exc:
            raise StorageError("write failed") from exc
        return key

    def get(self, key: str) -> bytes:
        try:
            return self._path(key).read_bytes()
        except OSError as exc:
            raise StorageError("read failed") from exc

    def delete(self, key: str) -> None:
        try:
            self._path(key).unlink(missing_ok=True)
        except OSError as exc:
            raise StorageError("delete failed") from exc


class ScannedStorage:
    """Storage whose uploads must pass a malware scan before being written."""

    def __init__(self, inner: AttachmentStorage, scanner: MalwareScanner) -> None:
        self._inner = inner
        self._scanner = scanner

    def scan(self, content: bytes) -> None:
        _scanned.set(None)
        self._scanner.scan(content)
        _scanned.set((id(self), hashlib.sha256(content).digest()))

    def put(self, content: bytes) -> str:
        marker = (id(self), hashlib.sha256(content).digest())
        if _scanned.get() != marker:
            self._scanner.scan(content)
        _scanned.set(None)
        return self._inner.put(content)

    def get(self, key: str) -> bytes:
        return self._inner.get(key)

    def delete(self, key: str) -> None:
        self._inner.delete(key)


def scan_upload(storage: AttachmentStorage, content: bytes, limit: int) -> None:
    """Scan an upload before format validation; oversized or empty input is left to it."""
    if isinstance(storage, ScannedStorage) and 0 < len(content) <= limit:
        storage.scan(content)


def build_attachment_storage(
    settings: Settings, scanner: MalwareScanner | None = None
) -> AttachmentStorage:
    storage = LocalAttachmentStorage(Path(settings.attachment_storage_dir))
    return ScannedStorage(storage, scanner or build_scanner(settings))
