from collections.abc import Callable, Iterator

import httpx2
import pytest

from sentinel.ingestion import fetching
from sentinel.ingestion.adapters.nvd import SECONDS_BETWEEN_REQUESTS
from sentinel.ingestion.domain import FetchError
from sentinel.ingestion.fetching import Fetcher, FetchPolicy, Pace

URL = "https://source.test/feed.json"


class Server:
    """Answers with each prepared reply in turn, then repeats the last one."""

    def __init__(self, *replies: httpx2.Response | Exception) -> None:
        self.replies = list(replies)
        self.received: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        reply = self.replies[min(len(self.received), len(self.replies) - 1)]
        self.received.append(request)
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
    assert len(server.received) == 3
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
    assert len(server.received) == 1


@pytest.mark.case("S1-01.4")
def test_oversized_payload_is_refused(fetcher: Callable[..., Fetcher]) -> None:
    server = Server(httpx2.Response(200, content=b"x" * 101))
    with pytest.raises(FetchError, match="larger than 100 bytes"):
        fetcher(server, max_bytes=100).fetch(URL)


class BreakingStream(httpx2.SyncByteStream):
    """Sends some bytes and then loses the connection."""

    def __init__(self, content: bytes) -> None:
        self.content = content

    def __iter__(self) -> Iterator[bytes]:
        yield self.content
        raise httpx2.ReadError("lost")


@pytest.mark.case("S3-01.5")
def test_interrupted_stream_continues_from_the_same_byte(
    fetcher: Callable[..., Fetcher], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fetching, "_CHUNK_BYTES", 2)
    server = Server(
        httpx2.Response(200, stream=BreakingStream(b"abcde")),
        httpx2.Response(503),
        httpx2.Response(206, content=b"efg"),
    )
    # "e" was received but not yet passed on, so it is asked for again.
    assert b"".join(fetcher(server).stream(URL)) == b"abcdefg"
    assert [request.headers.get("Range") for request in server.received] == [None, "bytes=4-", "bytes=4-"]


def test_stream_stops_if_the_source_starts_again(fetcher: Callable[..., Fetcher]) -> None:
    content = b"a" * fetching._CHUNK_BYTES
    server = Server(
        httpx2.Response(200, stream=BreakingStream(content)), httpx2.Response(200, content=content)
    )
    with pytest.raises(FetchError, match="cannot continue"):
        list(fetcher(server).stream(URL))


def test_stream_has_a_size_limit(fetcher: Callable[..., Fetcher]) -> None:
    server = Server(httpx2.Response(200, content=b"12345"))
    with pytest.raises(FetchError, match="larger than 4 bytes"):
        list(fetcher(server, max_stream_bytes=4).stream(URL))


@pytest.mark.case("S3-02.1")
def test_limit_of_nvd_is_never_exceeded() -> None:
    now = 0.0
    sent: list[float] = []

    def sleep(seconds: float) -> None:
        nonlocal now
        now += seconds

    def answer(_: httpx2.Request) -> httpx2.Response:
        nonlocal now
        sent.append(now)
        now += 0.1
        # Some requests fail, and are sent again.
        return httpx2.Response(503 if len(sent) % 7 == 0 else 200, content=b"page")

    client = httpx2.Client(transport=httpx2.MockTransport(answer))
    pace = Pace(SECONDS_BETWEEN_REQUESTS, clock=lambda: now, sleep=sleep)
    fetcher = Fetcher(client, sleep=sleep, pace=pace)
    for _ in range(50):
        fetcher.fetch(URL)
    assert len(sent) > 50
    # NVD allows 5 requests in any 30 seconds without a key.
    assert all(sixth - first >= 30 for first, sixth in zip(sent, sent[5:], strict=False))
