# ADR-034: Scenarios state their assumptions and are kept in versions

**Status:** Accepted, 27 December 2026

## Context
M3 compares defensive measures. No public data says how much a measure helps a given organisation, so the numbers come
from people. The gate asks that each result lists its assumptions and shows how far it moves when they change.

## Decision
- A new module, `scenarios`, beside `forecasting`. The two may not use each other, so a scenario never becomes a forecast.
- A scenario holds threats with their expected loss, measures with their cost, and **effects**: which measure reduces the
  loss of which threat, and by how much. The effects are its causal graph. They run from measures to threats only, so
  the graph has no loops.
- Every loss and effect is a **range** (low, likely, high) and names the **assumption** behind it. Without effects or
  assumptions a scenario is refused.
- Two measures against one threat multiply: 50% and 50% leave 25%. This independence is an assumption too, and each
  result says so.
- The planner tries **every combination** of up to 12 measures and returns the one that leaves the least loss within the
  limits: budget, required measures, measures that exclude each other, and a least reduction for a threat. Among equal
  ones it takes the cheapest.
- If no combination fits, it names **limits that contradict each other**, from which none can be left out.
- For each assumption, all its ranges go to their low and then to their high end. The result says whether another plan
  would be better then, how much is lost by keeping the first one, and which limits that one would break.
- A saved scenario is a version that the database refuses to change. Any change makes the next version.
- A made-up example and its result are open to everyone. Reading and changing saved scenarios needs the role analyst,
  because they can reveal the plans of an organisation, and anyone who signs in with Google becomes a viewer. A viewer
  can plan a draft, which is not saved.

## Consequences
- The result is as good as the ranges that people enter. It is exact for them, and nothing more.
- Combined changes of several assumptions are not tested, only one at a time.
- 12 measures are 4,096 combinations, and each further one doubles them.
- Nothing can be saved before sign-in is set up ([ADR-030](030-sign-in-with-google.md)).

## Alternatives
- An integer programming solver. It adds a dependency, and the product of reductions is not linear.
- One number for each input. The result would look more certain than its inputs.
- Random draws from the ranges. They need a distribution that nobody knows, and hide which assumption matters.
