"""Sessions, roles and the audit log. Callers commit."""

import hashlib
import secrets
import uuid
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from sentinel.accounts.domain import SESSION_LIFETIME, LastAdministratorError, Member, Outcome, Role
from sentinel.accounts.models import Account, AccountSession, AuditEntry

_TOKEN_BYTES = 32


def _digest(token: str) -> str:
    # The token is random and long, so a plain hash cannot be guessed back.
    return hashlib.sha256(token.encode()).hexdigest()


def _member(account: Account) -> Member:
    return Member(id=account.id, name=account.name, role=Role(account.role))


def start_session(session: Session, account_id: uuid.UUID, now: datetime) -> str:
    """Sign a person in and return the token for their browser."""
    session.execute(delete(AccountSession).where(AccountSession.expires_at <= now))
    token = secrets.token_urlsafe(_TOKEN_BYTES)
    session.add(
        AccountSession(
            token_sha256=_digest(token),
            account_id=account_id,
            created_at=now,
            expires_at=now + SESSION_LIFETIME,
        )
    )
    return token


def end_session(session: Session, token: str) -> None:
    session.execute(delete(AccountSession).where(AccountSession.token_sha256 == _digest(token)))


def member_for(session: Session, token: str, now: datetime) -> Member | None:
    """The person behind a token. Reads the role each time, so that a change counts at once."""
    account = session.scalar(
        select(Account)
        .join(AccountSession, AccountSession.account_id == Account.id)
        .where(
            AccountSession.token_sha256 == _digest(token),
            AccountSession.expires_at > now,
            Account.disabled_at.is_(None),
        )
    )
    return _member(account) if account else None


def members(session: Session) -> list[Member]:
    accounts = session.scalars(
        select(Account).where(Account.disabled_at.is_(None)).order_by(Account.name, Account.id)
    )
    return [_member(account) for account in accounts]


def set_role(session: Session, account_id: uuid.UUID, role: Role) -> Member | None:
    """Give a person another role. None if there is no such account."""
    # Locked in one order, so that two administrators cannot demote each other at the same time.
    administrators = session.scalars(
        select(Account)
        .where(Account.role == Role.ADMINISTRATOR, Account.disabled_at.is_(None))
        .order_by(Account.id)
        .with_for_update()
    ).all()
    account = session.scalar(
        select(Account).where(Account.id == account_id, Account.disabled_at.is_(None)).with_for_update()
    )
    if account is None:
        return None
    if role is not Role.ADMINISTRATOR and [item.id for item in administrators] == [account_id]:
        raise LastAdministratorError
    account.role = role
    return _member(account)


def record(
    session: Session,
    member: Member,
    action: str,
    outcome: Outcome,
    *,
    request_id: str,
    now: datetime,
    target: str | None = None,
) -> None:
    session.add(
        AuditEntry(
            at=now, account_id=member.id, action=action, target=target, outcome=outcome, request_id=request_id
        )
    )
