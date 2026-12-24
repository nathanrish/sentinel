"""HTTP fetching with retries and limits."""

import logging
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPStatus

import httpx2

from sentinel.ingestion.domain import FetchError

logger = logging.getLogger(__name__)

USER_AGENT = "sentinel-collector/0.1"
_RETRYABLE = {HTTPStatus.TOO_MANY_REQUESTS, HTTPStatus.REQUEST_TIMEOUT}


@dataclass(frozen=True, slots=True)
class FetchPolicy:
    max_attempts: int = 4
    first_delay_seconds: float = 1.0
    max_delay_seconds: float = 60.0
    max_bytes: int = 64 * 1024 * 1024


class _RetryableError(Exception):
    def __init__(self, reason: str, retry_after: float = 0.0) -> None:
        super().__init__(reason)
        self.retry_after = retry_after


class Fetcher:
    def __init__(
        self,
        client: httpx2.Client,
        policy: FetchPolicy | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client
        self._policy = policy or FetchPolicy()
        self._sleep = sleep

    def fetch(self, url: str) -> bytes:
        for attempt in range(1, self._policy.max_attempts + 1):
            try:
                return self._attempt(url)
            except _RetryableError as error:
                if attempt == self._policy.max_attempts:
                    raise FetchError(f"The source failed {attempt} times: {error}.") from error
                delay = self._delay(attempt, error.retry_after)
                logger.warning(
                    "fetch failed, retrying",
                    extra={"reason": str(error), "attempt": attempt, "delay_seconds": round(delay, 2)},
                )
                self._sleep(delay)
        raise AssertionError("unreachable")

    def _attempt(self, url: str) -> bytes:
        try:
            with self._client.stream("GET", url) as response:
                if response.status_code in _RETRYABLE or response.is_server_error:
                    raise _RetryableError(f"HTTP {response.status_code}", _retry_after(response))
                if not response.is_success:
                    raise FetchError(f"The source answered HTTP {response.status_code}.")
                return self._read(response)
        except httpx2.TransportError as error:
            raise _RetryableError(type(error).__name__) from error

    def _read(self, response: httpx2.Response) -> bytes:
        content = bytearray()
        for chunk in response.iter_bytes():
            content += chunk
            if len(content) > self._policy.max_bytes:
                raise FetchError(f"The payload is larger than {self._policy.max_bytes} bytes.")
        return bytes(content)

    def _delay(self, attempt: int, retry_after: float) -> float:
        backoff: float = self._policy.first_delay_seconds * 2 ** (attempt - 1)
        jitter = random.uniform(0, backoff / 2)  # noqa: S311 - spreads load, not a secret
        return min(max(backoff + jitter, retry_after), self._policy.max_delay_seconds)


def _retry_after(response: httpx2.Response) -> float:
    # The header may also hold a date. Ordinary backoff covers that case.
    value = response.headers.get("Retry-After", "")
    return float(value) if value.isdigit() else 0.0


def build_http_client() -> httpx2.Client:
    return httpx2.Client(
        timeout=httpx2.Timeout(30, connect=10), follow_redirects=True, headers={"User-Agent": USER_AGENT}
    )
