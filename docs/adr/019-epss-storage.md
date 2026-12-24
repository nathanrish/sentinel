# ADR-019: Store EPSS as current scores and a list of changes

**Status:** Accepted, 24 December 2026

## Context
EPSS publishes a score for about 434,000 CVEs every day. One row per CVE and day would add about 40 MB a day,
and [ADR-017](017-free-hosting.md) allows 500 MB for everything. In the 40 days before this decision, a normal
day changed about 5,000 scores. Three days changed far more, up to 234,000, without a new model version. The
percentile of almost every CVE moves every day.

## Decision
- **Current scores** of all CVEs are arrays of 1,000 scores and percentiles, keyed by the CVE ID without its last
  three digits. The whole list takes about 25 MB and is replaced with each new file.
- **History** is one row for each day on which a score changed. No change is left out, however small. The
  percentile is kept for the current day only.
- `SENTINEL_CVE_DETAIL_DAYS` ([ADR-018](018-cve-list-storage.md)) limits history to recent CVEs and KEV entries.
  Current scores are kept for every CVE.
- Each day's file is recorded with its model version and SHA-256. The files stay public at the source, so
  SENTINEL keeps no copy.
- The first collection reads `SENTINEL_EPSS_BACKFILL_DAYS` of history. Later ones fill any gap since the last day.

With 200 days of history and a detail window of 90 days, EPSS took 42 MB and the whole database 384 MB.

## Consequences
- A chart breaks its line where the model version changes, because the two sides are not comparable.
- A CVE that enters KEV later has history from that day on only.
- Filtering or sorting by EPSS needs a full scan of the arrays. No story asks for it yet.

## Alternatives
- Rounding, or leaving out small changes, would show scores that the source never published.
- Partitioning by day does not reduce the size.
