# ADR-029: Analysts judge links beside the sources

**Status:** Accepted, 25 December 2026

## Context
A source can be wrong about a link, and an analyst may know it. That judgement must be recorded without touching
what the source said.

## Decision
- A verdict is `supported`, `disputed` or `withdrawn`, with a reason, an author and a time.
- It is about one link: its start, its relation and its end. So it shows from both ends.
- Verdicts are append-only. The latest of each analyst stands, and analysts may disagree.
- The graph endpoint lists the standing verdicts beside the statements. A disputed link stays in the graph.
- With `?on=` the endpoint lists the verdicts that stood at the end of that day.
- Only a link that some source states now can be judged.

## Consequences
- A verdict is not evidence and changes no count, order or forecast.
- If a source stops stating a link, its verdicts stay on record but no longer show, except for earlier days.
- Vendors and products are known by number. If a vendor is later merged into another, verdicts on its links no
  longer show until they are given again.

## Alternatives
- A single verdict for the team: rejected, because it hides disagreement.
- Notes on a source's statement instead of on the link: rejected, because a corrected statement gets a new row and
  the note would be lost.
