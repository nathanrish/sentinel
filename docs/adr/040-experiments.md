# ADR-040: Experiments are declared first, judged by an evaluator and kept for good

**Status:** Accepted, 27 December 2026

## Context
Whoever tries many models finds one that looks good by luck, and whoever grades their own model finds reasons to like it.
Both get worse when programs write the candidates. The tests of M2 were declared by hand before they ran. The lab makes that
the only way.

## Decision
**Declaration**
- An experiment needs a question, a metric, a baseline, a failure criterion, a tolerance and a seed. **Without one of them it
  is refused.** The record exists before the program runs, so an experiment cannot vanish when its result disappoints.

**Evaluation**
- A candidate is a program. It runs in the [sandbox](039-lab-sandbox.md), gets training cases with their outcomes and test
  cases without, and prints a probability for each test case. **The outcomes of the test never enter the sandbox**, and the
  score is calculated outside.
- Rows are shuffled and numbered. A CVE number would let a program look up what its author remembers.
- **Leakage is refused before the program runs**: each input of each case carries the day when it was known, which must not
  be after the forecast.
- **The evaluator chooses the training cases**: those whose outcome was known before the day of the training. A challenge can
  have several such days, and the candidate then starts anew on each of them.
- The candidate passes only if the whole interval of its gain over the baseline lies above the declared minimum. The interval
  comes from a bootstrap over weeks, since cases of one week share causes.
- **Every experiment on the same test outcomes counts.** The allowed chance of a lucky win is divided by the number of
  attempts so far (Bonferroni).

**Record**
- The record keeps the declaration, the program, the hashes of the data, the image, the limits, the metrics and the verdict,
  also for rejected and broken candidates. The database refuses every change.
- An experiment can be repeated on data with the same hashes. The new run is added, and it says whether the metrics agree
  within the tolerance.

## Consequences
- The days on which inputs were known are claims of whoever builds the data. The evaluator checks them, but cannot verify
  them.
- A language model may have read about the outcomes of the test period, and a rare combination of inputs can be as telling as
  an identifier. Only cases that are younger than the model that wrote the program are safe from this. Experiments of
  agents are therefore [marked](042-research-agents.md).
- The division by attempts is strict, so a test set wears out. New cases arrive every day.
- The data themselves are not stored in the database, only their hashes. Whoever wants to repeat an experiment has to build
  the same data again.
- The first version handles outcomes that happen or not. Counts, such as the weekly KEV additions, need another metric.

## Alternatives
- MLflow or a similar tracker. Its records can be edited, and it judges nothing.
- One training for the whole test. It made a good model look useless in the [first trial of the lab](../research/lab-known-result.md).
- A second secret test set for the final check. It halves the few positive cases, and wears out as well.
