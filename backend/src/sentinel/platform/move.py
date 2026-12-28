"""Copies everything to a database on another server, once (ADR-046)."""

import logging
from datetime import UTC, datetime
from typing import cast

import psycopg
from psycopg import sql
from sqlalchemy import Connection, Engine, inspect, text

logger = logging.getLogger(__name__)

_VERSION_TABLE = "alembic_version"
_MARK = "Copied from another server"


class MoveError(Exception):
    """The new database is not a full copy, and must not be used."""


def move_database(source: Engine, target: Engine) -> bool:
    """Copy every row of `source` to the empty tables of `target`. False if that was done before.

    The copy is one transaction on each side: it shows the source at one moment, and a failure leaves nothing
    behind in the target.
    """
    with target.begin() as new:
        if (new.scalar(text(f"SELECT obj_description('{_VERSION_TABLE}'::regclass)")) or "").startswith(
            _MARK
        ):
            return False
        with source.connect().execution_options(isolation_level="REPEATABLE READ") as old:
            for connection in (old, new):
                # A whole table takes longer than any request may.
                connection.execute(text("SET LOCAL statement_timeout = 0"))
                connection.execute(text("SET LOCAL idle_in_transaction_session_timeout = 0"))
                # The comparison reads times as text.
                connection.execute(text("SET LOCAL timezone = 'UTC'"))
            tables = _tables(old)
            _check_ready(old, new, tables)
            for table in tables:
                columns = _stored_columns(old, table)
                if columns != _stored_columns(new, table):
                    raise MoveError(f"{table} has other columns in the new database.")
                _copy(old, new, table, columns)
                _continue_numbering(new, table)
                rows, digest = _fingerprint(old, table)
                if (rows, digest) != _fingerprint(new, table):
                    raise MoveError(f"{table} differs in the new database.")
                logger.info("table copied", extra={"table": table, "rows": rows})
        new.execute(text(f"COMMENT ON TABLE {_VERSION_TABLE} IS '{_MARK} on {datetime.now(UTC):%Y-%m-%d}'"))
    # Without this the first queries would be planned as if every table were empty.
    with target.connect().execution_options(isolation_level="AUTOCOMMIT") as new:
        new.execute(text("SET statement_timeout = 0"))
        for table in tables:
            _driver(new).execute(sql.SQL("ANALYZE {}").format(sql.Identifier(table)))
    return True


def _tables(connection: Connection) -> list[str]:
    """Every table, those that others refer to first."""
    ordered = inspect(connection).get_sorted_table_and_fkc_names()
    return [name for name, _ in ordered if name is not None and name != _VERSION_TABLE]


def _check_ready(old: Connection, new: Connection, tables: list[str]) -> None:
    version = text(f"SELECT version_num FROM {_VERSION_TABLE}")  # noqa: S608
    if old.scalar(version) != new.scalar(version):
        raise MoveError("The two databases have different schema versions.")
    if set(tables) != set(_tables(new)):
        raise MoveError("The two databases have different tables.")
    for table in tables:
        query = sql.SQL("SELECT EXISTS (SELECT FROM {})").format(sql.Identifier(table))
        if _driver(new).execute(query).fetchone() != (False,):
            raise MoveError(f"The new database is not empty: {table} has rows.")


def _stored_columns(connection: Connection, table: str) -> list[str]:
    """The columns that PostgreSQL does not compute itself."""
    return [column["name"] for column in inspect(connection).get_columns(table) if "computed" not in column]


def _copy(old: Connection, new: Connection, table: str, columns: list[str]) -> None:
    names = sql.SQL("{} ({})").format(
        sql.Identifier(table), sql.SQL(", ").join(sql.Identifier(column) for column in columns)
    )
    with (
        _driver(old).cursor() as reader,
        _driver(new).cursor() as writer,
        reader.copy(sql.SQL("COPY {} TO STDOUT").format(names)) as rows,
        writer.copy(sql.SQL("COPY {} FROM STDIN").format(names)) as saved,
    ):
        for block in rows:
            saved.write(block)


def _continue_numbering(connection: Connection, table: str) -> None:
    for column in inspect(connection).get_columns(table):
        if "identity" in column:
            query = sql.SQL("SELECT setval(pg_get_serial_sequence({}, {}), max({})) FROM {}").format(
                sql.Literal(table),
                sql.Literal(column["name"]),
                sql.Identifier(column["name"]),
                sql.Identifier(table),
            )
            _driver(connection).execute(query)


def _fingerprint(connection: Connection, table: str) -> tuple[int, int | None]:
    """The number of rows, and a sum of their hashes, which does not depend on their order."""
    query = sql.SQL("SELECT count(*), sum(hashtextextended(t::text, 0)) FROM {} AS t")
    row = _driver(connection).execute(query.format(sql.Identifier(table))).fetchone()
    return cast(tuple[int, int | None], row)


def _driver(connection: Connection) -> psycopg.Connection:
    return cast(psycopg.Connection, connection.connection.driver_connection)
