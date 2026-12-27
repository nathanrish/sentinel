# Do combined forecasts of KEV beat the single model: the test, declared in advance

Written on 27 December 2026, **before any combination was computed**. The scores of the baseline and of the Hawkes model on
the same weeks were known. A later change to this page is a new section at its end, with a date and a reason.

## Question
Story O1-01 wants several models combined, so that the forecast is more reliable than any one of them. Is a combination
better than the [baseline](kev-weekly-baseline.md) that makes the weekly forecast today?

## Target and data
Those of the [Hawkes test](kev-hawkes-protocol.md): the CVEs added to KEV in a week, from the catalogue of 23 December 2026,
103 tested weeks from 30 December 2024 to 20 December 2026. A forecast knows only the weeks up to two before its target.

## Members
| Name | What it says |
| --- | --- |
| 13 weeks | The baseline: the average of 13 weeks, with a spread learned from its past errors |
| 4 weeks | The same with 4 weeks, which follows changes faster |
| 52 weeks | The same with 52 weeks, which hardly follows them |
| Hawkes | The negative binomial Hawkes model, as it was tested |

The windows are round choices from both sides of 13. No other window was or will be tried.

## Combinations
A combination gives each count the weighted mean of the members' probabilities.

| Name | Weights |
| --- | --- |
| **Candidate: stacking** | Those that would have given past forecasts of the members the best log score |
| Variant: equal | One quarter each. Reported, but it cannot win |

- The weights for a week come only from weeks up to two before it, and from forecasts that the members made for those weeks
  without knowing them. The members forecast from the 79th week on, so the first tested week has 25 weeks to learn from.
- The weights are fitted by expectation maximisation from equal weights, in 500 steps.

## Decision
- **Metric:** the difference in mean log score from the baseline, with its 95% interval (Diebold-Mariano, Newey-West
  errors), as in the earlier tests.
- **The candidate wins** if the whole interval is below zero. Then it is built into the application, runs beside the baseline
  and has to prove itself on 26 live weeks, which is the gate of M6.
- **Otherwise the baseline stays alone**, and nothing is built. A combination that does not help makes a forecast only harder
  to explain and easier to break.
- The result is published either way.

## Known limits
- These weeks have now been used by several tests, and the baseline's window was chosen on them.
- 103 weeks can only show a large gain.
- All members read the same counts. A combination helps most if its members know different things.
