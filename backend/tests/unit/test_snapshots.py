import gzip
import hashlib
from pathlib import Path

import pytest

from sentinel.provenance.snapshots import FileSnapshotStore, SnapshotIntegrityError

CONTENT = b'{"exact":  "bytes"}\n'
DIGEST = hashlib.sha256(CONTENT).hexdigest()


@pytest.mark.case("S1-04.1")
def test_content_returns_unchanged_under_its_digest(tmp_path: Path) -> None:
    store = FileSnapshotStore(tmp_path)
    assert store.put(CONTENT) == DIGEST
    assert store.get(DIGEST) == CONTENT


@pytest.mark.case("S1-04.2")
def test_identical_content_is_stored_once_and_compressed(tmp_path: Path) -> None:
    store = FileSnapshotStore(tmp_path)
    store.put(CONTENT)
    store.put(CONTENT)
    files = [path for path in tmp_path.rglob("*") if path.is_file()]
    assert len(files) == 1
    assert gzip.decompress(files[0].read_bytes()) == CONTENT


@pytest.mark.case("S1-04.3")
@pytest.mark.parametrize("damaged", [b"not gzip", gzip.compress(b"other"), gzip.compress(CONTENT)[:-9]])
def test_damage_is_detected(tmp_path: Path, damaged: bytes) -> None:
    store = FileSnapshotStore(tmp_path)
    store.put(CONTENT)
    next(tmp_path.rglob("*.gz")).write_bytes(damaged)
    with pytest.raises(SnapshotIntegrityError):
        store.get(DIGEST)


@pytest.mark.case("S1-04.4")
@pytest.mark.parametrize("key", ["../../etc/passwd", "", "A" * 64, "a" * 63])
def test_other_keys_are_refused(tmp_path: Path, key: str) -> None:
    with pytest.raises(ValueError, match="SHA-256"):
        FileSnapshotStore(tmp_path).get(key)
