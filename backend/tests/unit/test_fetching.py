from collections.abc import Callable

import httpx2
import pytest

from sentinel.ingestion.domain import FetchError
from sentinel.ingestion.fetching import Fetcher, FetchPolicy

URL = "https://source.test/feed.json"


class Server:
    """Answers with each prepared reply in turn, then repeats the last one."""

    def __init__(self, *replies: httpx2.Response | Exception) -> None:
        self.replies = list(replies)
        self.requests = 0

    def __call__(self, _: httpx2.Request) -> httpx2.Response:
        reply = self.replies[min(self.requests, len(self.replies) - 1)]
        self.requests += 1
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def waits() -> list[float]:
    return []


@pytest.fixture
def fetcher(waits: list[float]) -> Callable[..., Fetcher]:
    def build(server: Server, **policy: float) -> Fetcher:
        client = httpx2.Client(transport=httpx2.MockTransport(server))
        return Fetcher(client, FetchPolicy(**policy), sleep=waits.append)

    return build


@pytest.mark.case("S1-01.1")
@pytest.mark.parametrize(
    "failure",
    [
        httpx2.ConnectError("refused"),
        httpx2.ReadTimeout("slow"),
        httpx2.Response(429),
        httpx2.Response(503),
    ],
)
def test_temporary_failure_is_retried(
    fetcher: Callable[..., Fetcher], waits: list[float], failure: httpx2.Response | Exception
) -> None:
    server = Server(failure, failure, httpx2.Response(200, content=b"data"))
    assert fetcher(server).fetch(URL) == b"data"
    assert len(waits) == 2
    assert waits[0] < waits[1]


@pytest.mark.case("S1-01.1")
def test_retries_have_a_limit(fetcher: Callable[..., Fetcher], waits: list[float]) -> None:
    server = Server(httpx2.Response(500))
    with pytest.raises(FetchError, match="failed 3 times: HTTP 500"):
        fetcher(server, max_attempts=3).fetch(URL)
    assert server.requests == 3
    assert len(waits) == 2


@pytest.mark.case("S1-01.2")
@pytest.mark.parametrize(("asked", "waited"), [("20", 20), ("9999", 60)])
def test_retry_after_is_respected_up_to_the_cap(
    fetcher: Callable[..., Fetcher], waits: list[float], asked: str, waited: float
) -> None:
    server = Server(httpx2.Response(429, headers={"Retry-After": asked}), httpx2.Response(200))
    fetcher(server).fetch(URL)
    assert waits == [waited]


@pytest.mark.case("S1-01.3")
@pytest.mark.parametrize("status", [400, 401, 403, 404])
def test_permanent_failure_is_not_retried(fetcher: Callable[..., Fetcher], status: int) -> None:
    server = Server(httpx2.Response(status))
    with pytest.raises(FetchError, match=f"HTTP {status}"):
        fetcher(server).fetch(URL)
    assert server.requests == 1


@pytest.mark.case("S1-01.4")
def test_oversized_payload_is_refused(fetcher: Callable[..., Fetcher]) -> None:
    server = Server(httpx2.Response(200, content=b"x" * 101))
    with pytest.raises(FetchError, match="larger than 100 bytes"):
        fetcher(server, max_bytes=100).fetch(URL)
