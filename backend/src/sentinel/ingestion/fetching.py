"""HTTP fetching with retries and limits."""

import logging
import random
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from http import HTTPStatus

import httpx2

from sentinel.ingestion.domain import FetchError, NotFoundError

logger = logging.getLogger(__name__)

USER_AGENT = "sentinel-collector/0.1"
_CHUNK_BYTES = 256 * 1024
_RETRYABLE = {HTTPStatus.TOO_MANY_REQUESTS, HTTPStatus.REQUEST_TIMEOUT}


@dataclass(frozen=True, slots=True)
class FetchPolicy:
    max_attempts: int = 4
    first_delay_seconds: float = 1.0
    max_delay_seconds: float = 60.0
    max_bytes: int = 128 * 1024 * 1024
    max_stream_bytes: int = 2 * 1024**3


class _RetryableError(Exception):
    def __init__(self, reason: str, retry_after: float = 0.0) -> None:
        super().__init__(reason)
        self.retry_after = retry_after


class Pace:
    """Keeps a source's limit on requests by leaving a pause between any two of them."""

    def __init__(
        self,
        seconds: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._seconds = seconds
        self._clock = clock
        self._sleep = sleep
        self._next = clock()

    def wait(self) -> None:
        if (remaining := self._next - self._clock()) > 0:
            self._sleep(remaining)
        self._next = self._clock() + self._seconds


class Fetcher:
    def __init__(
        self,
        client: httpx2.Client,
        policy: FetchPolicy | None = None,
        sleep: Callable[[float], None] = time.sleep,
        pace: Pace | None = None,
    ) -> None:
        self._client = client
        self._policy = policy or FetchPolicy()
        self._sleep = sleep
        self._pace = pace

    def fetch(self, url: str) -> bytes:
        """Return a payload that fits in memory."""
        failures = 0
        while True:
            try:
                with self._open(url) as response:
                    return self._read(response)
            except _RetryableError as error:
                failures += 1
                self._wait(error, failures)

    def stream(self, url: str) -> Iterator[bytes]:
        """Yield a large payload in parts. After a lost connection, continue from the same byte."""
        size = failures = 0
        while True:
            # Positions in a compressed response would not match the payload.
            headers = {"Accept-Encoding": "identity"} | ({"Range": f"bytes={size}-"} if size else {})
            try:
                with self._open(url, headers) as response:
                    if size and response.status_code != HTTPStatus.PARTIAL_CONTENT:
                        raise FetchError("The source cannot continue an interrupted download.")
                    for chunk in response.iter_bytes(_CHUNK_BYTES):
                        size += len(chunk)
                        if size > self._policy.max_stream_bytes:
                            raise _too_large(self._policy.max_stream_bytes)
                        failures = 0
                        yield chunk
                return
            except _RetryableError as error:
                failures += 1
                self._wait(error, failures)

    def _wait(self, error: _RetryableError, failures: int) -> None:
        if failures == self._policy.max_attempts:
            raise FetchError(f"The source failed {failures} times: {error}.") from error
        delay = self._delay(failures, error.retry_after)
        logger.warning(
            "fetch failed, retrying",
            extra={"reason": str(error), "attempt": failures, "delay_seconds": round(delay, 2)},
        )
        self._sleep(delay)

    @contextmanager
    def _open(self, url: str, headers: dict[str, str] | None = None) -> Iterator[httpx2.Response]:
        if self._pace:
            # Retries count too.
            self._pace.wait()
        try:
            with self._client.stream("GET", url, headers=headers) as response:
                if response.status_code in _RETRYABLE or response.is_server_error:
                    raise _RetryableError(f"HTTP {response.status_code}", _retry_after(response))
                if response.status_code == HTTPStatus.NOT_FOUND:
                    raise NotFoundError("The source answered HTTP 404.", response.status_code)
                if not response.is_success:
                    raise FetchError(
                        f"The source answered HTTP {response.status_code}.", response.status_code
                    )
                yield response
        except httpx2.TransportError as error:
            raise _RetryableError(type(error).__name__) from error

    def _read(self, response: httpx2.Response) -> bytes:
        content = bytearray()
        for chunk in response.iter_bytes():
            content += chunk
            if len(content) > self._policy.max_bytes:
                raise _too_large(self._policy.max_bytes)
        return bytes(content)

    def _delay(self, attempt: int, retry_after: float) -> float:
        backoff: float = self._policy.first_delay_seconds * 2 ** (attempt - 1)
        jitter = random.uniform(0, backoff / 2)  # noqa: S311 - spreads load, not a secret
        return min(max(backoff + jitter, retry_after), self._policy.max_delay_seconds)


def _too_large(limit: int) -> FetchError:
    return FetchError(f"The payload is larger than {limit} bytes.")


def _retry_after(response: httpx2.Response) -> float:
    # The header may also hold a date. Ordinary backoff covers that case.
    value = response.headers.get("Retry-After", "")
    return float(value) if value.isdigit() else 0.0


def build_http_client() -> httpx2.Client:
    return httpx2.Client(
        timeout=httpx2.Timeout(30, connect=10), follow_redirects=True, headers={"User-Agent": USER_AGENT}
    )
