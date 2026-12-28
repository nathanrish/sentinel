"""Exact copies of fetched payloads, stored under their SHA-256."""

import gzip
import hashlib
import os
import re
import tempfile
import zlib
from pathlib import Path
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from sentinel.platform.config import Settings
from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import Snapshot

_DIGEST = re.compile(r"[0-9a-f]{64}")


class SnapshotIntegrityError(Exception):
    """A stored snapshot no longer matches its digest."""


class SnapshotStore(Protocol):
    def put(self, content: bytes) -> str:
        """Store the content once and return its SHA-256."""
        ...

    def get(self, digest: str) -> bytes: ...


def _require_digest(key: str) -> None:
    if not _DIGEST.fullmatch(key):
        raise ValueError("a snapshot key must be a SHA-256 digest")


def _unpack(compressed: bytes, digest: str) -> bytes:
    try:
        content = gzip.decompress(compressed)
    except (EOFError, OSError, zlib.error) as error:
        raise SnapshotIntegrityError(digest) from error
    if hashlib.sha256(content).hexdigest() != digest:
        raise SnapshotIntegrityError(digest)
    return content


class FileSnapshotStore:
    """Gzip files in a local directory."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def put(self, content: bytes) -> str:
        digest = hashlib.sha256(content).hexdigest()
        path = self._path(digest)
        if path.exists():
            return digest
        path.parent.mkdir(parents=True, exist_ok=True)
        # Written under a temporary name and then renamed, so a crash never leaves a partial snapshot.
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
            file.write(gzip.compress(content, mtime=0))
            file.flush()
            os.fsync(file.fileno())
        Path(file.name).replace(path)
        return digest

    def get(self, digest: str) -> bytes:
        return _unpack(self._path(digest).read_bytes(), digest)

    def _path(self, digest: str) -> Path:
        _require_digest(digest)
        return self._directory / digest[:2] / f"{digest}.gz"


class DatabaseSnapshotStore:
    """Gzip content in PostgreSQL, for hosts without a lasting disk."""

    def __init__(self, sessions: SessionFactory) -> None:
        self._sessions = sessions

    def put(self, content: bytes) -> str:
        digest = hashlib.sha256(content).hexdigest()
        row = {"sha256": digest, "content": gzip.compress(content, mtime=0)}
        with self._sessions.begin() as session:
            session.execute(insert(Snapshot).values(row).on_conflict_do_nothing())
        return digest

    def get(self, digest: str) -> bytes:
        _require_digest(digest)
        with self._sessions() as session:
            compressed = session.scalar(select(Snapshot.content).where(Snapshot.sha256 == digest))
        if compressed is None:
            raise FileNotFoundError(digest)
        return _unpack(compressed, digest)


def build_snapshot_store(settings: Settings, sessions: SessionFactory) -> SnapshotStore:
    if settings.snapshot_store == "database":
        return DatabaseSnapshotStore(sessions)
    return FileSnapshotStore(settings.snapshot_dir)
