"""Roles and who holds them. No framework or database code."""

import uuid
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum

# A stolen session is useless after a working day.
SESSION_LIFETIME = timedelta(hours=12)


class Role(StrEnum):
    """Each role may do all that the ones before it may."""

    VIEWER = "viewer"
    ANALYST = "analyst"
    ADMINISTRATOR = "administrator"

    def includes(self, other: "Role") -> bool:
        order = list(Role)
        return order.index(self) >= order.index(other)


class Outcome(StrEnum):
    DONE = "done"
    REFUSED = "refused"


@dataclass(frozen=True)
class Identity:
    """Who a person is, as a sign-in service says."""

    issuer: str
    # The ID that never changes there.
    subject: str
    name: str
    # Only if the service vouches that the address is theirs.
    email: str | None


@dataclass(frozen=True)
class Member:
    """A person with an account."""

    id: uuid.UUID
    name: str
    email: str | None
    role: Role


class LastAdministratorError(Exception):
    """The change would leave nobody who can manage accounts."""
