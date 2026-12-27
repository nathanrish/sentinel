# ADR-016: Read-only API without accounts in M0

**Status:** Replaced by [ADR-028](028-accounts-and-writes.md) and [ADR-030](030-sign-in-with-google.md) on 27 December 2026

## Context
M0 shows public data to one operator. Accounts add a large attack surface and a lot of work.

## Decision
The M0 API serves only GET requests. Collectors run in the worker and cannot be started over HTTP. Access is
limited by the network or an authenticating proxy. Accounts and roles arrive with the first edits in M1.

## Consequences
- Exposing the app directly to the internet is unsupported until M1.
- A test fails if any operation other than GET appears in the API.

## Alternatives
Full accounts in M0 were rejected because nothing in M0 needs them.
