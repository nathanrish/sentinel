# ADR-011: One backend package with enforced modules

**Status:** Accepted, 24 December 2026

## Context
The handover proposes separate `services/` directories. ADR-001 chose a modular monolith, and separate
service directories invite separate builds, versions and duplicated setup before anything needs them.

## Decision
Keep one Python package, `sentinel`, with a module per bounded context, plus one `frontend` application.
Check the allowed dependencies between modules in CI.

## Consequences
- One build, one lockfile and one migration history.
- A module can still be split out later, because nothing outside its public functions is imported.
- Modules for later milestones are added when their work starts, not as empty directories.

## Alternatives
Separate services were rejected for their operating cost. An unchecked single package was rejected because
boundaries decay without a tool to enforce them.
