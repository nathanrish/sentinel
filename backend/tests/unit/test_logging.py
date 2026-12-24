import json
import logging

import pytest

from sentinel.platform.logging import JsonFormatter, log_context


def line(message: str, **fields: object) -> dict[str, object]:
    record = logging.makeLogRecord({"msg": message, "levelname": "INFO", "name": "sentinel.test", **fields})
    entry: dict[str, object] = json.loads(JsonFormatter().format(record))
    return entry


@pytest.mark.case("S6-04.2")
def test_every_line_has_the_id_of_its_run() -> None:
    with log_context(run_id="outer"):
        assert line("first")["run_id"] == "outer"
        with log_context(run_id="inner"):
            assert line("second", source="kev")["run_id"] == "inner"
        assert line("third")["run_id"] == "outer"
    assert "run_id" not in line("after")


@pytest.mark.case("S6-04.2")
@pytest.mark.parametrize(
    ("message", "expected"),
    [
        (
            "cannot reach postgresql+psycopg://user:hunter2@db:5432/x",
            "cannot reach postgresql+psycopg://user:***@db:5432/x",
        ),
        ("GET https://source.test/?apiKey=hunter2&page=1", "GET https://source.test/?apiKey=***&page=1"),
        ("nothing at 10:30 for a@b.test", "nothing at 10:30 for a@b.test"),
    ],
)
def test_secrets_are_hidden(message: str, expected: str) -> None:
    assert line(message)["message"] == expected
    assert line("field", reason=message)["reason"] == expected


@pytest.mark.case("S6-04.2")
def test_secret_in_an_exception_is_hidden() -> None:
    try:
        raise RuntimeError("postgresql://user:hunter2@db/x")
    except RuntimeError as error:
        entry = line("failed", exc_info=(type(error), error, error.__traceback__))
    assert "hunter2" not in str(entry["exception"])
