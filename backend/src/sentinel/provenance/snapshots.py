"""Exact copies of fetched payloads, stored under their SHA-256."""

import gzip
import hashlib
import os
import re
import tempfile
from pathlib import Path
from typing import Protocol

_DIGEST = re.compile(r"[0-9a-f]{64}")


class SnapshotIntegrityError(Exception):
    """A stored snapshot no longer matches its digest."""


class SnapshotStore(Protocol):
    def put(self, content: bytes) -> str:
        """Store the content once and return its SHA-256."""
        ...

    def get(self, digest: str) -> bytes: ...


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
        try:
            content = gzip.decompress(self._path(digest).read_bytes())
        except (EOFError, OSError) as error:
            if isinstance(error, FileNotFoundError):
                raise
            raise SnapshotIntegrityError(digest) from error
        if hashlib.sha256(content).hexdigest() != digest:
            raise SnapshotIntegrityError(digest)
        return content

    def _path(self, digest: str) -> Path:
        if not _DIGEST.fullmatch(digest):
            raise ValueError("a snapshot key must be a SHA-256 digest")
        return self._directory / digest[:2] / f"{digest}.gz"
