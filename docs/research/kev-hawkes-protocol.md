# Do KEV additions trigger each other: the test, declared in advance

Written on 27 December 2026, **before any of these models was fitted to KEV**. The baseline's result on the same
weeks was known. A later change to this page is a new section at its end, with a date and a reason.

## Question
A Hawkes model says that each event makes more events likely for a while. Does that forecast the weekly number of KEV
additions better than the [baseline](kev-weekly-baseline.md), which only averages the last 13 weeks?

## Target and data
The target, the data and the test are those of the baseline, so that nothing but the model differs:

- The number of CVEs added in a Monday-to-Sunday week, by `dateAdded` in the catalogue of 23 December 2026.
- A forecast knows only days up to the end of the week two weeks before its target.
- 103 weeks are tested, 30 December 2024 to 20 December 2026. Each model is fitted again for each of them, on every day
  since 2 January 2023.

## Models
KEV gives days and not times, so the models count events per day. The expected count of day *d* is

> weekday share(*d*) × 7 × ( *μ* + *α* × Σ over earlier days *s* of *β* (1 − *β*)^(*d* − *s* − 1) × count(*s*) )

*μ* is the steady rate, *α* the number of additions that one addition causes, and 1/*β* the mean delay in days.

| Name | Given the past, a day's count is |
| --- | --- |
| **Candidate** | Negative binomial, because CISA often adds several CVEs at once |
| Variant | Poisson, the usual Hawkes model. Reported, but it cannot win |

- Weekday shares are the shares in the training days, with one addition for each weekday on top.
- The other parameters maximise the likelihood, with 0 ≤ *α* ≤ 0.99 and 1/60 ≤ *β* ≤ 1, from fixed starting points.
- 20,000 simulated paths from the last known day to the end of the target week, with a fixed seed, give the week's mean
  and variance. The forecast is the negative binomial with these two, the same family as the baseline's.

## Decision
- **Metric:** the difference in mean log score between the candidate and the baseline, with its 95% interval
  (Diebold-Mariano, Newey-West errors), as the baseline's own test computes it.
- **The candidate wins** if the whole interval is below zero. Otherwise the baseline stays.
- **A neural Hawkes model is tried only if the candidate wins.** It has many more parameters, and there are about 1,000
  events. If the simple form of the idea shows no gain, a flexible one could only find chance patterns.
- The result is published either way, with the mean error and the coverage of the 80% interval.

## Known limits
- The baseline's 13-week window was chosen on these weeks, which favours the baseline a little.
- 103 weeks can only show a large gain. The baseline's own gain over Poisson barely passed this test.
