# Which new CVEs to read first: what daily lists would have found

**A list with the 5% highest forecasts of each day held 62 of the 134 CVEs that CISA listed later. A list of the same length by raw
EPSS held 41.** 28 December 2026.

The lists come from the forecasts of the [declared test](kev-30-days-result.md): the logistic regression, refitted each month, on
127,230 CVEs published from July 2025 to November 2026. Each day of publication gets a list of its own, as in the application.

| Period | CVEs a day on the list | Found by the forecasts | Found by raw EPSS | Difference, 95% interval |
| --- | --- | --- | --- | --- |
| Whole period | 13 | 62 of 134 (46%) | 41 (31%) | 16 points (6 to 26) |
| EPSS v4, until 13 June 2026 | 8 | 36 of 63 (57%) | 22 (35%) | 22 points (9 to 34) |
| EPSS v5, from 14 June 2026 | 23 | 26 of 71 (37%) | 19 (27%) | 10 points (-4 to 23) |

## How far to trust it
- **More than half of the later listings were not on any list**, and fewer than 1 in 100 CVEs on a list was listed.
- Since EPSS v5 the gain over raw EPSS is not proven: its interval includes zero.
- The rule was chosen after the test, on months that are used up. The live record of the lists is the first clean test of it.
- A listing is CISA's decision. A CVE without one may still matter to somebody.

## Reproduce it
```sh
cd backend
uv run sentinel-research warnings kev30.csv.gz
```

The dataset is built as described [there](kev-30-days-result.md#reproduce-it). Every figure is in
[the result file](results/kev-warnings-2026-12-27.json).
