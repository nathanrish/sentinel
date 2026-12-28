# ADR-033: Forecasts for new CVEs, stored by day and not shown yet

**Status:** Accepted, 27 December 2026. [ADR-045](045-daily-reading-list.md) lets analysts see the order.

## Context
A logistic regression won the [declared test](../research/kev-30-days-result.md) of which new CVEs enter KEV within 30 days.
It expected twice as many listings as there were after June 2026, so its probabilities need proof on CVEs that nobody
has seen. The hosted database has about 30 MB left, and 500 CVEs or more are published each day.

## Decision
- The model is a **JSON file in the repository**: its version, the hash of its training data, and one weight for each input. The
  application adds up the weights itself. The file also holds the benchmark (calibrated EPSS) and the base rate.
- **Training and application read a CVE with the same code**, from the same daily archives.
- Each day of publication is forecast **once, within 12 hours of its cutoff**. CISA lists CVEs later in the day, during working
  hours in the USA. A day that cannot be forecast in time is recorded as withheld, and never filled in.
- The forecasts of a day are **one compressed row**, which the database refuses to change. That takes about 10 KB a day.
- When day 30 has passed, the model, the benchmark and the base rate are **scored on the same CVEs**.
- **No API or screen shows the forecasts.** Showing them is a new decision, once there are enough outcomes.
- A model is never retrained in place. A new one has a new version and starts its own record.

## Consequences
- With about 10 listings a month, it takes at least half a year to say whether the probabilities hold.
- The forecasts cannot be queried by CVE in SQL. Nothing needs that while they are not shown.
- The archives are read once a day, up to 10 MB.

## Alternatives
- One row for each CVE. It would take several times the space.
- The CVE records in the database. They are changed in place and collected at other times than the archives, so the
  model would see something else than in training.
