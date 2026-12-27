"""Sign-in with Google. Both addresses are for the browser, not for scripts."""

import logging
import secrets
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

from sentinel.accounts import service
from sentinel.accounts.domain import SESSION_LIFETIME
from sentinel.accounts.google import Attempt, GoogleClient, SignInError
from sentinel.api.access import SESSION_COOKIE, WriterDep
from sentinel.api.dependencies import SettingsDep
from sentinel.api.errors import Problem

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/sign-in", tags=["accounts"])

CALLBACK_PATH = "/api/v1/sign-in/google"
_ATTEMPT_COOKIE = "__Host-sentinel-sign-in"
_ATTEMPT_SECONDS = 600
# The front page is for visitors. Whoever signs in wants to work.
_START = "/command-center"
_FAILED = f"{_START}?sign-in=failed"


def _google(request: Request) -> GoogleClient:
    client: GoogleClient | None = request.app.state.google
    if client is None:
        raise HTTPException(404, "Sign-in is not set up on this server.")
    return client


def _redirect(address: str) -> RedirectResponse:
    response = RedirectResponse(address, status_code=303)
    response.delete_cookie(_ATTEMPT_COOKIE, secure=True, httponly=True, samesite="lax")
    return response


@router.get("", status_code=303, response_class=RedirectResponse, responses={404: {"model": Problem}})
def start(request: Request) -> RedirectResponse:
    """Send the browser to Google."""
    google = _google(request)
    attempt = Attempt.new()
    response = RedirectResponse(google.address(attempt), status_code=303)
    response.set_cookie(
        _ATTEMPT_COOKIE,
        ".".join((attempt.state, attempt.nonce, attempt.verifier)),
        max_age=_ATTEMPT_SECONDS,
        secure=True,
        httponly=True,
        # Google's answer comes from another site, so "strict" would lose the cookie.
        samesite="lax",
    )
    return response


@router.get("/google", status_code=303, response_class=RedirectResponse, responses={404: {"model": Problem}})
def finish(
    request: Request,
    writer: WriterDep,
    settings: SettingsDep,
    code: Annotated[str, Query(max_length=2000)] = "",
    state: Annotated[str, Query(max_length=200)] = "",
) -> RedirectResponse:
    """Take Google's answer and start a session."""
    google = _google(request)
    attempt = _attempt(request)
    if attempt is None or not secrets.compare_digest(state.encode(), attempt.state.encode()) or not code:
        # Also when the person pressed "Cancel" at Google.
        logger.info("sign-in not finished")
        return _redirect(_FAILED)
    try:
        identity = google.identify(code, attempt)
    except SignInError as error:
        logger.warning("sign-in refused", extra={"reason": str(error)})
        return _redirect(_FAILED)
    now = datetime.now(UTC)
    account_id = service.sign_in(writer, identity, settings.first_administrator, now)
    if account_id is None:
        logger.warning("sign-in refused", extra={"reason": "The account is disabled."})
        return _redirect(_FAILED)
    response = _redirect(_START)
    response.set_cookie(
        SESSION_COOKIE,
        service.start_session(writer, account_id, now),
        max_age=int(SESSION_LIFETIME.total_seconds()),
        secure=True,
        httponly=True,
        samesite="lax",
    )
    return response


def _attempt(request: Request) -> Attempt | None:
    parts = request.cookies.get(_ATTEMPT_COOKIE, "").split(".")
    return Attempt(*parts) if len(parts) == len(Attempt.__slots__) and all(parts) else None
