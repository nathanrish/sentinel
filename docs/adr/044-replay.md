# ADR-044: A replay reads the record as of a moment, and evidence can be checked by anyone

**Status:** Accepted, 27 December 2026

## Context
A forecast is worth something only if it was made in advance and from what was known then. SENTINEL already keeps when it
learned each fact, when it issued each forecast, and the exact files it fetched. Nobody could see that from outside.

## Decision
- **A replay is a query and not a copy.** `GET /replay?at=` filters the append-only records by the moment SENTINEL recorded
  them: collections that had ended, forecasts issued, outcomes scored, corrections written. KEV is rebuilt from its events.
- An outcome or a correction from later is left out, also when its forecast is shown.
- **Each forecast hands out its evidence**: the kept file byte for byte, its SHA-256, and whether that file still gives the same
  counts and the same forecast when the model runs again.
- A file that was changed or lost is reported as such.
- Both are public, as the forecasts are. The files are KEV catalogues, which are CC0.

## Consequences
- The replay covers the KEV forecasts and what they rest on. CVE records, EPSS scores and ATT&CK are changed in place to fit into
  the free database, so their state on a past day cannot be shown. The replay names only their last collection by then.
- When the model changes, old forecasts can no longer be made again, but their counts can still be checked.
- **It does not prove the times to somebody who distrusts the operator.** The database refuses changes, but who runs it could
  replace it. An outside witness would close that gap, for example a hash of each forecast published in the repository.

## Alternatives
- Restoring the backup of a day. It is exact for everything, but takes minutes and a second database.
- Temporal tables for every source. They would outgrow the database.
