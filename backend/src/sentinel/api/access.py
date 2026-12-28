"""Who is asking, and whether they may. Every route that changes something needs `allow`."""

from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from sentinel.accounts import service
from sentinel.accounts.domain import Member, Outcome, Role
from sentinel.api.caching import mark_personal

# A browser accepts this prefix only over HTTPS, for this host alone.
SESSION_COOKIE = "__Host-sentinel"


def _writer(request: Request) -> Iterator[Session]:
    """A session that may write. It commits only if the route succeeds."""
    with request.app.state.writer_factory.begin() as session:
        yield session


WriterDep = Annotated[Session, Depends(_writer, scope="function")]


def current_member(request: Request) -> Member | None:
    mark_personal(request)
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    with request.app.state.session_factory() as session:
        return service.member_for(session, token, datetime.now(UTC))


def action_name(request: Request) -> str:
    return f"{request.method} {request.scope['route'].path}"


def _refuse_other_sites(request: Request) -> None:
    # Browsers set this header themselves, and no page can change it.
    if request.headers.get("Sec-Fetch-Site") != "same-origin":
        raise HTTPException(403, "Changes are only accepted from SENTINEL's own pages.")


def allow(role: Role) -> Callable[[Request], Member]:
    """Let a request through only for a signed-in person with this role or a higher one."""

    def _check(request: Request) -> Member:
        if request.method != "GET":
            _refuse_other_sites(request)
        member = current_member(request)
        if member is None:
            raise HTTPException(401, "Sign in first.")
        if not member.role.includes(role):
            # In a transaction of its own, because the request itself fails.
            with request.app.state.writer_factory.begin() as session:
                service.record(
                    session,
                    member,
                    action_name(request),
                    Outcome.REFUSED,
                    request_id=request.state.request_id,
                    now=datetime.now(UTC),
                )
            raise HTTPException(403, f"This needs the role {role}.")
        return member

    return _check


ViewerDep = Annotated[Member, Depends(allow(Role.VIEWER))]
AnalystDep = Annotated[Member, Depends(allow(Role.ANALYST))]
AdministratorDep = Annotated[Member, Depends(allow(Role.ADMINISTRATOR))]
