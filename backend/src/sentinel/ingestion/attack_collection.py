"""Collects releases of MITRE ATT&CK. Each stored state names the releases it holds for (ADR-020)."""

import hashlib
import json
import logging
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict, dataclass
from datetime import datetime
from itertools import batched
from typing import Any
from uuid import UUID

from sqlalchemy import Engine, func, select, update
from sqlalchemy import insert as plain_insert
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import InstrumentedAttribute, Session

from sentinel.ingestion.adapters import attack
from sentinel.ingestion.adapters.attack import Release
from sentinel.ingestion.domain import ChangeCounts, MalformedPayloadError
from sentinel.ingestion.fetching import Fetcher
from sentinel.ingestion.runs import CollectionResult, RunRecorder, utc_now
from sentinel.ingestion.storage import require_space
from sentinel.intelligence.domain import AttackObject, AttackReference, AttackRelationship
from sentinel.intelligence.models import (
    AttackObjectRow,
    AttackReferenceRow,
    AttackRelationshipRow,
    AttackReleaseRow,
)
from sentinel.platform.db import build_session_factory
from sentinel.provenance.domain import Classification, RunStatus
from sentinel.provenance.models import Entity

logger = logging.getLogger(__name__)

_ROWS_PER_INSERT = 2000


@dataclass(frozen=True, slots=True)
class _AttackSource:
    id: str = attack.SOURCE_ID
    name: str = attack.SOURCE_NAME
    homepage_url: str = attack.HOMEPAGE_URL
    licence: str = attack.LICENCE


class AttackCollector:
    def __init__(
        self,
        engine: Engine,
        fetcher: Fetcher,
        database_limit_mb: int | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._runs = RunRecorder(engine, clock)
        self._sessions = build_session_factory(engine)
        self._fetcher = fetcher
        self._database_limit_mb = database_limit_mb
        self._clock = clock

    def collect(self) -> CollectionResult:
        return self._runs.record(_AttackSource(), self._run)

    def _run(self, run_id: UUID) -> None:
        version = attack.newest_version(self._fetcher.fetch(attack.INDEX_URL))
        with self._sessions() as session:
            last = session.scalars(
                select(AttackReleaseRow).order_by(AttackReleaseRow.number.desc()).limit(1)
            ).first()
        if last and attack.version_key(last.version) >= attack.version_key(version):
            self._finish(run_id, last.version, last.released_at, seen=self._stored())
            return
        require_space(self._sessions, self._database_limit_mb)
        content = self._fetcher.fetch(attack.release_url(version))
        release = attack.parse_release(content)
        if release.version != version:
            raise MalformedPayloadError(f"The file for ATT&CK {version} holds release {release.version}.")
        for rejected in release.rejected:
            logger.warning(
                "record rejected",
                extra={
                    "source": attack.SOURCE_ID,
                    "record_id": rejected.record_id,
                    "reason": rejected.reason,
                },
            )
        row = AttackReleaseRow(
            number=last.number + 1 if last else 1,
            version=version,
            released_at=release.released_at,
            retrieved_at=self._clock(),
            source_url=attack.release_url(version),
            content_sha256=hashlib.sha256(content).digest(),
            copyright=release.copyright,
        )
        with self._sessions.begin() as session:
            changes = _save(session, row, release)
        self._finish(
            run_id,
            version,
            release.released_at,
            changes=changes,
            seen=len(release.objects) + len(release.relationships),
            rejected=len(release.rejected),
        )

    def _stored(self) -> int:
        """How many objects and relationships the current release has."""
        with self._sessions() as session:
            return sum(
                session.scalar(select(func.count()).select_from(table).where(table.until_release.is_(None)))
                or 0
                for table in (AttackObjectRow, AttackRelationshipRow)
            )

    def _finish(
        self,
        run_id: UUID,
        version: str,
        released_at: datetime,
        *,
        changes: ChangeCounts = ChangeCounts(),  # noqa: B008 - immutable
        seen: int,
        rejected: int = 0,
    ) -> None:
        self._runs.update(
            run_id,
            status=RunStatus.SUCCEEDED,
            finished_at=self._clock(),
            retrieved_at=self._clock(),
            source_version=version,
            source_released_at=released_at,
            records_seen=seen,
            records_added=changes.added,
            records_changed=changes.changed,
            records_removed=changes.removed,
            records_rejected=rejected,
        )
        logger.info("collection succeeded", extra={"source": attack.SOURCE_ID, "version": version})


def _save(session: Session, row: AttackReleaseRow, release: Release) -> ChangeCounts:
    session.add(row)
    session.flush()
    entities = _entity_ids(session, release.objects)
    references = _reference_ids(session, [*release.objects, *release.relationships])
    objects = {entities[item.stix_id]: _object_values(item, references) for item in release.objects}
    relationships = {
        UUID(item.stix_id.removeprefix("relationship--")): _relationship_values(item, entities, references)
        for item in release.relationships
    }
    first = _apply(session, AttackObjectRow, AttackObjectRow.entity_id, row.number, objects)
    second = _apply(session, AttackRelationshipRow, AttackRelationshipRow.stix_id, row.number, relationships)
    return ChangeCounts(
        first.added + second.added, first.changed + second.changed, first.removed + second.removed
    )


def _apply[K](
    session: Session,
    table: type[AttackObjectRow] | type[AttackRelationshipRow],
    key: InstrumentedAttribute[K],
    number: int,
    new: Mapping[K, dict[str, Any]],
) -> ChangeCounts:
    """End the states that the release changes, and add its new ones. The rest stays as it is."""
    hashes = {item: _digest(values) for item, values in new.items()}
    current: dict[K, bytes] = {
        item: digest
        for item, digest in session.execute(
            select(key, table.content_sha256).where(table.until_release.is_(None))
        )
    }
    removed = current.keys() - new.keys()
    changed = {item for item in current.keys() & new.keys() if current[item] != hashes[item]}
    for part in batched(removed | changed, _ROWS_PER_INSERT, strict=False):
        session.execute(
            update(table)
            .where(table.until_release.is_(None), key.in_(part))
            .values(until_release=number)
            .execution_options(synchronize_session=False)
        )
    added = new.keys() - current.keys()
    rows = (
        {key.key: item, "first_release": number, "content_sha256": hashes[item], **values}
        for item, values in new.items()
        if item in added or item in changed
    )
    for batch in batched(rows, _ROWS_PER_INSERT, strict=False):
        session.execute(plain_insert(table), list(batch))
    return ChangeCounts(len(added), len(changed), len(removed))


def _object_values(item: AttackObject, references: Mapping[AttackReference, int]) -> dict[str, Any]:
    values = {name: list(value) if isinstance(value, tuple) else value for name, value in _fields(item)}
    return values | {"reference_ids": [references[reference] for reference in item.references]}


def _fields(item: AttackObject) -> Iterable[tuple[str, Any]]:
    return ((name, value) for name, value in asdict(item).items() if name not in {"stix_id", "references"})


def _relationship_values(
    item: AttackRelationship, entities: Mapping[str, int], references: Mapping[AttackReference, int]
) -> dict[str, Any]:
    return {
        "source_id": attack.SOURCE_ID,
        "classification": Classification.SOURCE_CLAIM,
        "type": item.type,
        "from_entity_id": entities[item.source],
        "to_entity_id": entities[item.target],
        "description": item.description,
        "reference_ids": [references[reference] for reference in item.references],
    }


def _digest(values: Mapping[str, Any]) -> bytes:
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).digest()


def _entity_ids(session: Session, objects: Iterable[AttackObject]) -> dict[str, int]:
    keys = [{"entity_type": f"attack-{item.kind}", "key": item.stix_id} for item in objects]
    for part in batched(keys, _ROWS_PER_INSERT, strict=False):
        session.execute(insert(Entity).values(list(part)).on_conflict_do_nothing())
    rows = session.execute(select(Entity.key, Entity.id).where(Entity.entity_type.startswith("attack-")))
    return {key: entity_id for key, entity_id in rows}


def _reference_ids(
    session: Session, items: Iterable[AttackObject | AttackRelationship]
) -> dict[AttackReference, int]:
    digests = {reference: _digest(asdict(reference)) for item in items for reference in item.references}
    rows = [{"content_sha256": digest, **asdict(reference)} for reference, digest in digests.items()]
    for part in batched(rows, _ROWS_PER_INSERT, strict=False):
        session.execute(insert(AttackReferenceRow).values(list(part)).on_conflict_do_nothing())
    ids = {
        digest: reference_id
        for digest, reference_id in session.execute(
            select(AttackReferenceRow.content_sha256, AttackReferenceRow.id)
        )
    }
    return {reference: ids[digest] for reference, digest in digests.items()}
