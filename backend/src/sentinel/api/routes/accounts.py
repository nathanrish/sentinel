"""The signed-in person, and the roles of everybody."""

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict

from sentinel.accounts import service
from sentinel.accounts.domain import LastAdministratorError, Outcome, Role
from sentinel.api.access import (
    SESSION_COOKIE,
    AdministratorDep,
    ViewerDep,
    WriterDep,
    action_name,
    current_member,
)
from sentinel.api.dependencies import SessionDep
from sentinel.api.errors import Problem

router = APIRouter(tags=["accounts"])

_REFUSALS: dict[int | str, dict[str, Any]] = {401: {"model": Problem}, 403: {"model": Problem}}


class SessionMember(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    role: Role


class CurrentSession(BaseModel):
    # Null for a visitor who has not signed in.
    member: SessionMember | None
    # Whether this server offers a way to sign in.
    sign_in: bool


class MemberOut(SessionMember):
    id: uuid.UUID
    email: str | None


class RoleChange(BaseModel):
    role: Role


@router.get("/session")
def read_session(request: Request) -> CurrentSession:
    """Who is signed in."""
    member = current_member(request)
    return CurrentSession(
        member=SessionMember.model_validate(member) if member else None,
        sign_in=request.app.state.google is not None,
    )


@router.delete("/session", status_code=204, responses=_REFUSALS)
def sign_out(request: Request, response: Response, _: ViewerDep, writer: WriterDep) -> None:
    service.end_session(writer, request.cookies[SESSION_COOKIE])
    response.delete_cookie(SESSION_COOKIE, secure=True, httponly=True, samesite="lax")


@router.get("/accounts", responses=_REFUSALS)
def list_accounts(_: AdministratorDep, session: SessionDep) -> list[MemberOut]:
    return [MemberOut.model_validate(member) for member in service.members(session)]


@router.put(
    "/accounts/{account_id}/role",
    responses={**_REFUSALS, 404: {"model": Problem}, 409: {"model": Problem}},
)
def change_role(
    account_id: uuid.UUID, change: RoleChange, request: Request, member: AdministratorDep, writer: WriterDep
) -> MemberOut:
    try:
        changed = service.set_role(writer, account_id, change.role)
    except LastAdministratorError as error:
        raise HTTPException(409, "SENTINEL needs at least one administrator.") from error
    if changed is None:
        raise HTTPException(404, "There is no such account.")
    service.record(
        writer,
        member,
        action_name(request),
        Outcome.DONE,
        target=f"{account_id} {change.role}",
        request_id=request.state.request_id,
        now=datetime.now(UTC),
    )
    return MemberOut.model_validate(changed)
