# ADR-013: Append-only raw records and events, with projections

**Status:** Accepted, 24 December 2026

## Context
Analysts must trace any claim, and forecasts must be tested on what was known at the time. Overwriting a
record when its source changes destroys both.

## Decision
Raw records, events and evidence are inserted and never updated or deleted. Database triggers enforce it.
Current state, such as the KEV list, lives in projection tables updated in the same transaction.

## Consequences
- History can be replayed, and projections rebuilt.
- Storage grows with change, not with collection frequency, because unchanged entries add nothing.
- Lawful removal of stored data will need a deliberate, audited procedure.

## Alternatives
Updating rows with an audit log was rejected because the log is easily incomplete. A dedicated event store
was rejected as unnecessary at this scale.
