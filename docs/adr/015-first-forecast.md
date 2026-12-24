# ADR-015: Weekly KEV additions as the first forecast

**Status:** Assumed, awaiting the product owner. 24 December 2026

## Context
A first forecast needs an outcome that is public, unambiguous and frequent.

## Decision
Forecast how many CVEs CISA adds to KEV in the next Monday-to-Sunday week in UTC, with an 80% interval. Use a
negative binomial fitted to the last 13 weeks as the baseline.

## Consequences
- Outcomes arrive weekly from the first adapter.
- The target measures CISA's listing activity, not attacks, and every screen must say so.
- A trial over 103 weeks gave a log score of 2.68 and 86% coverage. Story S2-03 must reproduce it in this repository.

## Alternatives
Per-CVE probability of KEV entry is more useful but has rare positives and must beat EPSS. It is planned for M2.
