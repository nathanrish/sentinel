# ADR-035: Effects are estimated only where a causal graph identifies them

**Status:** Accepted, 27 December 2026

## Context
A planner needs to know what a measure does. Data on past measures shows what went together with them, and
organisations that patch faster differ in many other ways. The handover rules out calling such a correlation a cause.

## Decision
- `sentinel.research.effects` takes a **causal graph** that a person states, including the causes that nobody measured.
- It looks for measured variables that close every path between treatment and outcome except the causal one (the
  back-door criterion). If there are none, it **declines and names the hidden cause**. It also declines if the graph has
  no path from treatment to outcome, if the data lacks a variable, or if the treatment hardly varies on its own.
- The estimate is least squares with an error for each row, and a 95% interval. It lists its assumptions.
- Every estimate says **how strong a hidden cause would have to be** to explain it away, after
  [Cinelli and Hazlett (2020)](https://doi.org/10.1111/rssb.12348), beside what the measured variables explain.
- It is a tool for research and is not in the application. Nothing copies an estimate into a scenario: a person enters
  the range and names the estimate as the basis of the assumption.

## Consequences
- The answer is only as good as the graph, which the data cannot prove.
- Some effects that other methods could identify are declined, for example through a mediator or an instrument.
- An effect that differs between organisations comes out as one weighted average.
- SENTINEL's public sources hold no data on measures and losses, so there is no estimate yet, only the tested method.

## Alternatives
- A library such as DoWhy or EconML. They cover far more methods, at the price of many dependencies for one estimator.
- Matching or weighting. They avoid the straight line, but need more data and a second sensitivity analysis.
