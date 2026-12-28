"""Which answers a shared cache, such as a CDN, may keep (ADR-047). Without `shared_cache`, none may."""

from collections.abc import Callable
from datetime import timedelta
from http import HTTPStatus

from fastapi import Request, Response

PRIVATE = "no-store"


def shared_cache(
    fresh: timedelta = timedelta(minutes=5), stale: timedelta = timedelta(minutes=5)
) -> Callable[[Request], None]:
    """Mark a route whose answer is the same for everybody. The last mark on a route counts.

    After `fresh`, the cache may hand out the old answer for up to `stale` while it asks for a new one.
    """
    policy = (
        f"public, max-age=0, s-maxage={fresh.total_seconds():.0f}, "
        f"stale-while-revalidate={stale.total_seconds():.0f}"
    )

    def _mark(request: Request) -> None:
        request.state.shared_cache = policy

    return _mark


def mark_personal(request: Request) -> None:
    """Called wherever the answer can depend on who asks. This wins over `shared_cache`."""
    request.state.personal = True


def cache_control(request: Request, response: Response) -> str:
    if request.method != "GET" or response.status_code != HTTPStatus.OK or "set-cookie" in response.headers:
        return PRIVATE
    if getattr(request.state, "personal", False):
        return PRIVATE
    policy: str = getattr(request.state, "shared_cache", PRIVATE)
    return policy
