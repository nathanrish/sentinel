# ADR-014: Open-source dependencies only

**Status:** Accepted, 24 December 2026

## Context
The product owner asked for everything to be open source, including this repository.

## Decision
Publish under Apache License 2.0. Every tool and library that is shipped or needed to build and run SENTINEL
must carry an OSI-approved licence. CI checks package licences. Prefer permissive licences.

## Consequences
- `psycopg` is LGPL. It is used unmodified as a library, which is compatible.
- Object storage must be an open implementation. M0 uses a local directory behind an interface.
- AI features must support an open-weight model run by an open-source server.
- GitHub is used for hosting and CI but nothing needed to run SENTINEL depends on it.

## Alternatives
AGPL would require operators of modified versions to publish their changes. It was not chosen because it
discourages adoption by the security teams this is for.
