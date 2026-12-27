# Which new CVEs will enter KEV within 30 days: the test, declared in advance

Written on 27 December 2026, **before any model was trained or scored**. Only the counts below were known.
A later change to this page is a new section at its end, with a date and a reason.

## Question
At the end of the day after a CVE is published, how likely is it that CISA adds it to KEV by day 30?

Days are UTC. Publication is day 0, and the forecast is made at the end of day 1. At that moment every CVE of six
days checked, from March 2024 to November 2026, had an EPSS score. On day 0 only 6% to 33% had one.

- **Positive:** `dateAdded` in KEV is on day 2 to 30.
- **Left out:** CVEs in KEV by the end of day 1, and CVEs rejected by then. The first are already known.
- **Pending:** CVEs whose day 30 has not passed. They are never counted as negative.

The target is CISA's listing, not exploitation. A CVE can be exploited and never listed.

## Data, as it was at the end of day 1
| Input | Source |
| --- | --- |
| CVE record | The CVE List's own daily archives of changed records, for days 0 and 1. Available from July 2023 |
| EPSS | The file of day 1 |
| Outcome | `dateAdded` in the KEV catalogue |

Today's CVE record must not be used: scores, references and CISA's own assessment are added later, partly because a
CVE was exploited. A day whose archive is missing is left out and counted, not filled from later data.

| Published | CVEs | In KEV by day 1 | Positive |
| --- | --- | --- | --- |
| July 2023 to June 2024 | 35,076 | 54 | 48 |
| July 2024 to June 2025 | 43,217 | 63 | 63 |
| **Test:** 1 July 2025 to 13 June 2026, EPSS v4 | 55,765 | 61 | 64 |
| **Test:** 14 June to 24 November 2026, EPSS v5 | 72,475 | 52 | 73 |

About 1 CVE in 900 is positive in the test period.

## Models
Refitted at the start of each test month, on every CVE published since July 2023 whose day 30 had passed by then.

| Name | Model |
| --- | --- |
| Base rate | The share of positives in the training data |
| **Benchmark** | EPSS, turned into this target by a logistic regression on its log-odds |
| **Candidate 1** | Logistic regression with an L2 penalty |
| **Candidate 2** | Gradient-boosted trees |

EPSS forecasts exploitation in the next 30 days, which is another event. Its raw score is therefore compared by
ranking only, and its calibrated form by probability.

Candidates see EPSS, the CVSS vector, the weakness, the issuer, the number and kind of references, whether the vendor
had earlier KEV entries, and CISA's assessment of exploitation (SSVC). Settings are chosen inside the training data,
in order of time.

## How the winner is decided
- **Metric:** the mean log loss over the whole test period, against the benchmark.
- **A candidate wins** if the interval of the difference lies fully below zero. The interval comes from 10,000 bootstrap
  samples of publication weeks. With two candidates it is a 97.5% interval for each, so 95% together.
- If neither wins, the result is published as negative, and EPSS stays the only score that SENTINEL shows.

Also reported, without deciding: Brier score, calibration, average precision, and precision and recall for the top
0.1%, 1% and 5% of CVEs, each with 95% intervals.

## Known weaknesses, and what is reported for each
- **CISA's own signal.** CISA writes both the SSVC assessment and KEV. Each candidate is also scored without SSVC. If it
  wins only with SSVC, the text must say that it mostly follows CISA's assessment.
- **EPSS changed its model** on 17 March 2025, in the training data, and on 15 June 2026, in the test period. Results are
  also given for each part of the test period.
- **Few positives.** With 137 in the test period, a small gain cannot be told from chance.
- **Missing inputs.** The test is repeated with EPSS missing, and with the CVE record missing.
- **KEV's history** comes from today's catalogue. Entries that CISA removed or re-dated before 24 December 2026 are
  not visible.
