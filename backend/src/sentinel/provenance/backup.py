"""Daily copies of what cannot be collected again (ADR-023)."""

import hashlib
import logging
import os
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from typing import cast

import psycopg
from sqlalchemy import Engine, func, select, text

from sentinel.platform.db import Base, build_session_factory
from sentinel.provenance.backup_stores import BackupStore
from sentinel.provenance.models import Backup

logger = logging.getLogger(__name__)

KEEP = 90
_PREFIX = "sentinel-"
_TIMEOUT_SECONDS = 90


class BackupError(Exception):
    """A backup could not be made, or is not what was stored."""


class BackupService:
    def __init__(
        self,
        engine: Engine,
        store: BackupStore,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._engine = engine
        self._sessions = build_session_factory(engine)
        self._store = store
        self._clock = clock

    def run_if_due(self) -> None:
        """Make the first backup of the day."""
        with self._sessions() as session:
            last = session.scalar(select(func.max(Backup.taken_at)))
        if last is None or last.astimezone(UTC).date() < self._clock().astimezone(UTC).date():
            self.run()

    def run(self) -> str:
        """Store a backup, read it back, and delete those beyond the newest `KEEP`. Returns its name."""
        taken_at = self._clock().astimezone(UTC)
        name = f"{_PREFIX}{taken_at:%Y-%m-%dT%H%M%SZ}.dump"
        content = _dump(self._engine)
        digest = hashlib.sha256(content).hexdigest()
        self._store.put(name, content)
        stored = self._store.get(name)
        if hashlib.sha256(stored).hexdigest() != digest:
            raise BackupError(f"{name} differs from what was stored.")
        # Reads the whole archive, without a database.
        _run(["pg_restore", "--file=/dev/null"], stored)

        with self._sessions.begin() as session:
            session.add(Backup(name=name, taken_at=taken_at, size_bytes=len(content), sha256=digest))
        # The names start with the time, so they sort by age.
        old = sorted(name for name in self._store.names() if name.startswith(_PREFIX))[:-KEEP]
        if old:
            self._store.delete(old)
        logger.info("backup stored", extra={"backup": name, "bytes": len(content), "deleted": len(old)})
        return name


def _dump(engine: Engine) -> bytes:
    """The whole schema, with the rows of every table that is not marked as rebuilt."""
    with engine.connect() as connection:
        schema = connection.scalars(text("SELECT current_schema()")).one()
        # Read while the connection is open. Without a pool it closes at the end of this block.
        info = cast(psycopg.Connection, connection.connection.driver_connection).info
        address, password = info.dsn, info.password
    # The address leaves out the password, because other processes can see arguments.
    environment = os.environ | ({"PGPASSWORD": password} if password else {})
    command = [
        "pg_dump",
        "--format=custom",
        "--no-owner",
        "--no-privileges",
        f"--dbname={address}",
    ]
    # A shared server has other schemas that this user may not read. Every new database already has `public`,
    # so naming that one would make the restore fail.
    if schema != "public":
        command.append(f'--schema="{schema}"')
    command += [
        f'--exclude-table-data="{schema}"."{table.name}"'
        for table in Base.metadata.sorted_tables
        if table.info.get("rebuilt")
    ]
    return _run(command, environment=environment)


def _run(
    command: list[str], content: bytes | None = None, environment: dict[str, str] | None = None
) -> bytes:
    try:
        return subprocess.run(  # noqa: S603 - the arguments are ours
            command, input=content, env=environment, capture_output=True, check=True, timeout=_TIMEOUT_SECONDS
        ).stdout
    except FileNotFoundError as error:
        raise BackupError(f"{command[0]} is not installed.") from error
    except subprocess.TimeoutExpired as error:
        raise BackupError(f"{command[0]} took longer than {_TIMEOUT_SECONDS} seconds.") from error
    except subprocess.CalledProcessError as error:
        raise BackupError(f"{command[0]} failed: {error.stderr.decode(errors='replace').strip()}") from error
