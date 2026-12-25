# ADR-020: Store ATT&CK as states that hold for a range of releases

**Status:** Accepted, 24 December 2026

## Context
MITRE publishes ATT&CK for Enterprise as numbered releases. An older release has to stay readable, because
references name a technique as it was at the time. One release holds about 2,250 objects and 20,650
relationships, and its file is 55 MB. From one release to the next most of them stay the same: 20.2 added 176
to 20.1 and changed none. [ADR-017](017-free-hosting.md) allows 500 MB for everything.

## Decision
- **One row per state.** Each object and relationship names the first release it holds for, and the release that
  changed or dropped it. A new release adds only what differs.
- The first collection loads the newest release. Later ones read MITRE's index and load the newest release once.
  Beta releases are ignored.
- A load is one transaction. A release that lacks an object it lists is refused.
- **Relationships need evidence.** The database refuses one without a type, a source, a classification and at
  least one reference. Where MITRE cites no report, the reference is MITRE's own page.
- "Sub-technique of" and "revoked by" are fields of an object, not relationships. Detection guidance is not
  collected.
- Objects are identified by their STIX ID. An ATT&CK ID is unique within one kind only: retired mitigations
  share the ID of a technique.
- SENTINEL shows a link between a CVE and a technique only where a source states one
  ([ADR-024](024-technique-claims.md)).

Two releases take 15 MB.

## Consequences
- A release published between two collections, or before the first one, is not available.
- Releases can only be added in order.
- The mobile and industrial control system matrices would be separate sources.

## Alternatives
- A full copy per release is simpler, but takes about 15 MB for each.
- Keeping MITRE's files would add 55 MB each, and they stay public at the source.
