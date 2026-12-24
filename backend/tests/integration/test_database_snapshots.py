import gzip
import hashlib

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from sentinel.platform.db import SessionFactory
from sentinel.provenance.models import Snapshot
from sentinel.provenance.snapshots import DatabaseSnapshotStore, SnapshotIntegrityError

CONTENT = b'{"exact":  "bytes"}\n'
DIGEST = hashlib.sha256(CONTENT).hexdigest()


@pytest.fixture
def store(session_factory: SessionFactory) -> DatabaseSnapshotStore:
    return DatabaseSnapshotStore(session_factory)


@pytest.mark.case("S0-08.1")
def test_content_returns_unchanged_and_is_stored_once(
    store: DatabaseSnapshotStore, session_factory: SessionFactory
) -> None:
    assert store.put(CONTENT) == store.put(CONTENT) == DIGEST
    assert store.get(DIGEST) == CONTENT
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Snapshot)) == 1


@pytest.mark.case("S0-08.2")
@pytest.mark.parametrize("damaged", [b"not gzip", gzip.compress(b"other"), gzip.compress(CONTENT)[:-9]])
def test_damage_is_detected(
    store: DatabaseSnapshotStore, session_factory: SessionFactory, damaged: bytes
) -> None:
    with session_factory.begin() as session:
        session.add(Snapshot(sha256=DIGEST, content=damaged))
    with pytest.raises(SnapshotIntegrityError):
        store.get(DIGEST)


@pytest.mark.case("S0-08.2")
def test_missing_and_malformed_keys_are_refused(store: DatabaseSnapshotStore) -> None:
    with pytest.raises(FileNotFoundError):
        store.get(DIGEST)
    with pytest.raises(ValueError, match="SHA-256"):
        store.get("../etc/passwd")


@pytest.mark.case("S0-08.3")
@pytest.mark.parametrize("change", ["DELETE FROM snapshots", "UPDATE snapshots SET content = ''"])
def test_a_snapshot_cannot_be_changed(
    store: DatabaseSnapshotStore, session_factory: SessionFactory, change: str
) -> None:
    store.put(CONTENT)
    with pytest.raises(DBAPIError), session_factory.begin() as session:
        session.execute(text(change))
