"""Places outside the database that keep its backups."""

from pathlib import Path
from typing import Protocol

from vercel.blob import sync as blob


class BackupStore(Protocol):
    def put(self, name: str, content: bytes) -> None: ...

    def get(self, name: str) -> bytes: ...

    def names(self) -> list[str]: ...

    def delete(self, names: list[str]) -> None: ...


class DirectoryBackupStore:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def put(self, name: str, content: bytes) -> None:
        self._directory.mkdir(parents=True, exist_ok=True)
        unfinished = self._directory / f".{name}"
        unfinished.write_bytes(content)
        unfinished.replace(self._directory / name)

    def get(self, name: str) -> bytes:
        return (self._directory / name).read_bytes()

    def names(self) -> list[str]:
        return [path.name for path in self._directory.glob("[!.]*")]

    def delete(self, names: list[str]) -> None:
        for name in names:
            (self._directory / name).unlink()


class VercelBlobBackupStore:
    """A private Vercel Blob store. Its token comes from the variable that Vercel sets for the project."""

    def put(self, name: str, content: bytes) -> None:
        blob.put_blob(name, content, access="private", content_type="application/octet-stream")

    def get(self, name: str) -> bytes:
        return blob.get_blob(name, access="private").body

    def names(self) -> list[str]:
        return [item.pathname for item in blob.query_blobs()]

    def delete(self, names: list[str]) -> None:
        blob.delete_blob(names)
