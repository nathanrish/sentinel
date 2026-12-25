# ADR-028: Roles, sessions and guarded writes

**Status:** Proposed. How people prove who they are is open and gets its own decision. 25 December 2026

## Context
M1 adds the first edits: notes and disputes by analysts. Each needs a known author. Until now the API only read
(ADR-016), and Vercel Authentication does not tell the app who the visitor is.

## Decision
- Three roles, each including the one before: viewer, analyst, administrator. A new account is a viewer.
- An account is known by who vouches for the person and the ID used there, not by a name or an address.
- A session is a random token in a cookie that only HTTPS requests to this host carry and that scripts cannot
  read. The database keeps its SHA-256. A session lasts 12 hours, and backups leave sessions out.
- The role is read on each request, so a change or a disabled account counts at once.
- Every route that changes something depends on `allow(role)`. It refuses requests that the browser does not mark
  as coming from SENTINEL's own pages (`Sec-Fetch-Site`), then strangers, then too low a role.
- Refusals by role and all changes go to an audit log that the database keeps append-only.
- Reading routes keep a connection that cannot write. Routes that write get a second one.

## Consequences
- With no way to sign in yet, every write is refused.
- A script that calls a write needs a session and must send `Sec-Fetch-Site: same-origin`. That is no loss of
  safety: the header protects a person's browser, not the server from scripts.
- A test tries every operation other than GET as a stranger, so a route without the guard fails CI.

## Alternatives
- Signed tokens without a table: rejected, because they cannot be ended before they expire.
- CSRF tokens in each form: rejected, because current browsers all send `Sec-Fetch-Site`.
- Row-level security in PostgreSQL: rejected for now, because all data is visible to all roles.
