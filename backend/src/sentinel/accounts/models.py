"""Tables for accounts, their sessions and the audit log. The audit log is append-only."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Identity, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from sentinel.accounts.domain import Outcome, Role
from sentinel.platform.db import REBUILT, Base

_Timestamp = DateTime(timezone=True)


def _one_of(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(item.value) for item in values)})"


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint(_one_of("role", Role), name="role"),
        UniqueConstraint("issuer", "subject"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Who vouches for the person, and the ID that never changes there. A name or an address can change.
    issuer: Mapped[str]
    subject: Mapped[str]
    name: Mapped[str]
    # Tells an administrator who it is. Never used to recognise the person.
    email: Mapped[str | None]
    role: Mapped[str] = mapped_column(default=Role.VIEWER)
    created_at: Mapped[datetime] = mapped_column(_Timestamp)
    disabled_at: Mapped[datetime | None] = mapped_column(_Timestamp)


class AccountSession(Base):
    __tablename__ = "account_sessions"
    # Left out of backups, so that a restore does not sign anybody in again.
    __table_args__ = REBUILT

    # The token itself is only in the person's browser, so a copy of the database lets nobody in.
    token_sha256: Mapped[str] = mapped_column(primary_key=True)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(_Timestamp)
    expires_at: Mapped[datetime] = mapped_column(_Timestamp)


class AuditEntry(Base):
    __tablename__ = "audit_entries"
    __table_args__ = (
        CheckConstraint(_one_of("outcome", Outcome), name="outcome"),
        Index(None, "account_id", "at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    at: Mapped[datetime] = mapped_column(_Timestamp)
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    action: Mapped[str]
    # What it was done to, such as another account.
    target: Mapped[str | None]
    outcome: Mapped[str]
    # Finds the request in the server's log.
    request_id: Mapped[str]
