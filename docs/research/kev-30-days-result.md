# Which new CVEs will enter KEV within 30 days: the result

27 December 2026. [The test](kev-30-days-protocol.md) was declared and pushed before any model was trained.
[Every figure](results/kev-30-days-2026-12-27.json) is in the repository.

**The logistic regression wins the declared test against EPSS. The boosted trees do not.** The gain is real but small,
and since the CVE volume doubled in mid-2026 the model has expected about twice as many listings as there were. It is good
enough to test on new CVEs, not to be shown as a probability.

## The declared test
127,230 CVEs published from 1 July 2025 to 24 November 2026, 134 of them listed on day 2 to 30.

| Model | Log loss | Difference from the benchmark, 97.5% interval | Wins | Expected listings (134 happened) |
| --- | --- | --- | --- | --- |
| Base rate | 0.00830 | -0.00031 (-0.00077 to 0.00017) | | 167 |
| Benchmark: calibrated EPSS | 0.00862 | | | 334 |
| **Logistic regression** | **0.00763** | **-0.00099 (-0.00126 to -0.00072)** | **Yes** | 249 |
| Boosted trees | 0.00822 | -0.00040 (-0.00094 to 0.00036) | No | 308 |
| Logistic, without SSVC | 0.00773 | -0.00089 (-0.00120 to -0.00059) | Yes | 277 |
| Boosted trees, without SSVC | 0.00822 | -0.00039 (-0.00093 to 0.00037) | No | 308 |

Lower is better. The logistic regression also wins without CISA's own assessment (SSVC), so it does not merely repeat it.

## What it means for an analyst
Share of the later listings that are among the CVEs ranked highest, with 95% intervals:

| Ranked by | Top 0.1% | Top 1% | Top 5% |
| --- | --- | --- | --- |
| Raw EPSS | 5% (1 to 11) | 11% (5 to 19) | 20% (12 to 29) |
| Logistic regression | 4% (1 to 8) | 15% (6 to 22) | 36% (26 to 45) |
| Logistic, without SSVC | 4% (1 to 8) | 10% (6 to 18) | 41% (33 to 50) |

An analyst who reads 5% of all new CVEs finds 36% of the later listings instead of 20%, and still misses most. Fewer than
1 in 100 of those CVEs is listed. For the very top of the list the model is no better than EPSS.

## When EPSS changed its model
| EPSS model | CVEs | Listed | Benchmark | Logistic | Difference, 97.5% interval |
| --- | --- | --- | --- | --- | --- |
| v4, until 13 June 2026 | 55,640 | 63 | 0.00845 | 0.00761 | -0.00084 (-0.00123 to -0.00045) |
| v5, from 14 June 2026 | 71,590 | 71 | 0.00874 | 0.00764 | -0.00110 (-0.00151 to -0.00075) |

After the change, the benchmark expected 244 listings and 71 happened. The logistic regression expected 156. EPSS v5 and the higher volume
of CVEs came at about the same time, so this test cannot tell their effects apart.

## With missing inputs
The logistic regression has a log loss of 0.00774 without EPSS and 0.00827 without the CVE record, against 0.00763 with both.
Without the record it is about as good as the base rate.

## Checked afterwards, so not part of the declared test
The benchmark did worse than the base rate, though not clearly. So the logistic regression was also compared with the base
rate, from the same forecasts, by the same method:

| Period | Difference from the base rate, 97.5% interval |
| --- | --- |
| Whole test | -0.00068 (-0.00117 to -0.00024) |
| EPSS v4 | -0.00123 (-0.00182 to -0.00071) |
| EPSS v5 | -0.00025 (-0.00093 to 0.00038) |

**Since June 2026 there is no proof that it beats the base rate.** Part of its win in that period comes from a benchmark that had
become worse. The gain in the top 5% over raw EPSS is 16 percentage points (3 to 29). At 0.1% and 1% there is no clear gain.

## How far to trust it
- 134 listings are few. Every interval above is wide.
- The target is CISA's listing, not exploitation.
- 9 publication days have no complete archive and are left out: 0.7% of all days.
- 2% of the CVEs have no EPSS score on day 1. The models see that it is missing.
- Another test on these months would no longer be a clean one. The next must use CVEs published later.

## What follows
The logistic regression may enter the application under [ADR-032](../adr/032-research-outside-the-application.md). It should first
make forecasts for new CVEs in the prediction ledger, without showing them as probabilities, until enough outcomes show
whether its numbers hold.

## Reproduce it
```sh
cd backend
uv run sentinel-research download archives --last 2026-12-25
uv run sentinel-research build archives kev30.csv.gz --last 2026-12-25
uv run sentinel-research test kev30.csv.gz
```

The dataset's SHA-256 starts with `f09d532a8b21`. Two runs of the logistic regression gave the same scores. CISA may
change its catalogue later, which would change the dataset.
