import json
from datetime import UTC, datetime

import httpx2
import pytest

from sentinel.provenance.backup_stores import VercelBlobBackupStore

STORE = "abc123"
TOKEN = f"vercel_blob_rw_{STORE}_secret"
FILES = f"https://{STORE}.private.blob.vercel-storage.com/"


class Blob:
    """Vercel's storage API as its Python package uses it."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.access: list[str] = []

    def answer(self, request: httpx2.Request) -> httpx2.Response:
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        if str(request.url).startswith(FILES):
            return httpx2.Response(200, content=self.files[request.url.path[1:]])
        if request.method == "PUT":
            name = request.url.params["pathname"]
            self.files[name] = request.read()
            self.access.append(request.headers["x-vercel-blob-access"])
            return httpx2.Response(200, json=self._describe(name))
        if request.method == "POST":
            for url in json.loads(request.read())["urls"]:
                del self.files[url.removeprefix(FILES)]
            return httpx2.Response(200, json=None)
        blobs = [self._describe(name) for name in self.files]
        return httpx2.Response(200, json={"blobs": blobs, "hasMore": False})

    def _describe(self, name: str) -> dict[str, object]:
        return {
            "url": FILES + name,
            "downloadUrl": f"{FILES}{name}?download=1",
            "pathname": name,
            "contentType": "application/octet-stream",
            "contentDisposition": "attachment",
            "etag": '"1"',
            "size": len(self.files[name]),
            "uploadedAt": datetime(2026, 12, 25, tzinfo=UTC).isoformat(),
        }


@pytest.mark.case("S6-06.5")
def test_backups_are_private_and_can_be_read_listed_and_deleted(monkeypatch: pytest.MonkeyPatch) -> None:
    api = Blob()
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", TOKEN)
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", lambda _, request: api.answer(request))
    store = VercelBlobBackupStore()
    store.put("a.dump", b"first")
    store.put("b.dump", b"second")
    assert api.access == ["private", "private"]
    assert store.get("a.dump") == b"first"
    assert store.names() == ["a.dump", "b.dump"]
    store.delete(["a.dump"])
    assert store.names() == ["b.dump"]
