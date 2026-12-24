# ADR-021: Precompute the overview

**Status:** Accepted, 24 December 2026

## Context
The command center counts every CVE by severity, week and score. On the free database
([ADR-017](017-free-hosting.md)) that scan took about four seconds with 300,000 of 450,000 records, and an index
for it would use storage that the CVE List needs ([ADR-018](018-cve-list-storage.md)). The data changes only
when a collection runs, every six hours.

## Decision
- The worker builds the whole overview after the forecast step and again after the last collection, and stores
  it as one JSON row in `overviews`. A run that the host cuts off has then already stored the first one.
- A deployment rebuilds the row with `sentinel overview` after the migrations, because its format may have changed.
- The API returns that row with the time it was built. If there is none, or its format is of another version,
  the API builds the overview for that request.
- The row holds every listed KEV entry, about 1,900, so that the browser filters all panels without new requests.
- The overview is a projection. It can be rebuilt at any time and holds nothing that is not stored elsewhere.

## Consequences
- Where nothing rebuilds the row after a change of format, requests are slow until the next collection.
- The previous version of the API builds the overview itself during such a deployment, for a minute or so.
- KEV has to stay in the low thousands for one response to hold it. CISA adds about seven entries a week.

## Alternatives
- A materialised view needs one refresh per query shape and cannot hold the rises in EPSS scores.
- A cache in the API would be cold for most requests, because the host starts and stops its copies.
