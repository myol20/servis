"""Private object storage for case attachments."""

import os
import re
import uuid
from pathlib import Path
from typing import Protocol

from app.core.config import Settings

_KEY = re.compile(r"^[0-9a-f]{32}$")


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


def build_attachment_storage(settings: Settings) -> AttachmentStorage:
    return LocalAttachmentStorage(Path(settings.attachment_storage_dir))
