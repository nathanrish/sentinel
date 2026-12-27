# ADR-036: Tabletop exercises stay abstract

**Status:** Accepted, 27 December 2026

## Context
A tabletop exercise lets a team talk through an intrusion before one happens. SENTINEL is public, so an exercise must
not teach anyone how to break in. The handover allows abstract and defensive simulations only.

## Decision
- An exercise is a row of **stages**. Each has a name, the signs that the team could see, questions to discuss, an
  average time until the next stage, and an average time until it is noticed. There is **no field for how a stage is
  done**, and exercises come from the code only, not from visitors.
- A new or changed exercise needs the [review](../security/tabletop-review.md) that story C4-01 asks for.
- The simulation plays 1,000 runs. Each day the intruder may reach the next stage, and the team may notice. After the
  response time the team ends the intrusion, unless the goal was reached first.
- **The same seed gives the same result.** The first run is shown day by day, to play through.
- As in [ADR-034](034-scenarios.md), every number names an assumption, and the result is repeated with each assumption
  at both ends of its range. All variants use the same random numbers, so only the assumption makes the difference.

## Consequences
- The numbers are made up. An exercise is for discussion and measures nobody's defences.
- A team cannot enter its own numbers yet.
- With 1,000 runs, a share is uncertain by up to about 3 points.

## Alternatives
- Exercises built from ATT&CK techniques. They would be closer to real incidents, and also closer to instructions.
- An exact calculation. It is possible for shares, but gives no course of events to play through.
