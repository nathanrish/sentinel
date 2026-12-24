"""JSON logs on standard output."""

import json
import logging
import re
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime

_STANDARD_FIELDS = frozenset(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}

# A password in an address, and a key in a query.
_SECRETS = re.compile(
    r"""(://[^:/@\s"]*:)[^@/\s"]+(?=@)|([?&](?:api_?key|token|password)=)[^&\s"]+""", re.IGNORECASE
)

_context: ContextVar[dict[str, str]] = ContextVar("log_context", default={})  # noqa: B039


@contextmanager
def log_context(**fields: str) -> Iterator[None]:
    """Add these fields, such as an ID, to every line that is logged inside."""
    token = _context.set(_context.get() | fields)
    try:
        yield
    finally:
        _context.reset(token)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        entry |= _context.get()
        entry |= {key: value for key, value in vars(record).items() if key not in _STANDARD_FIELDS}
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        line = json.dumps(entry, default=str)
        return _SECRETS.sub(lambda match: f"{match[1] or match[2]}***", line)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=level, handlers=[handler], force=True)
    # httpx2 logs every request URL at INFO, and future sources may carry keys in theirs.
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    # The scheduler logs every heartbeat at INFO.
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
