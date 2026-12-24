# ADR-015: Weekly KEV additions as the first forecast

**Status:** Assumed, awaiting the product owner. 24 December 2026

## Context
A first forecast needs an outcome that is public, unambiguous and frequent.

## Decision
Forecast how many CVEs CISA adds to KEV in the next Monday-to-Sunday week in UTC, with an 80% interval. Use a
negative binomial around the average of the last 13 complete weeks as the baseline. Issue each forecast
before its week starts, and score it from the first complete collection after the week ends.

## Consequences
- Outcomes arrive weekly from the first adapter.
- The target measures CISA's listing activity, not attacks, and every screen must say so.
- The week before the target is still incomplete when a forecast is issued, so the model never uses it.
- [The backtest](../research/kev-weekly-baseline.md) shows a better spread than Poisson and the same mean error.

## Alternatives
Per-CVE probability of KEV entry is more useful but has rare positives and must beat EPSS. It is planned for M2.
