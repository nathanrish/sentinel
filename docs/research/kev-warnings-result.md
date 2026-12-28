# Would warnings about new CVEs be useful: the past record

**Not yet. At any threshold that still finds something, 98 of 100 warnings or more would have been wrong.** So SENTINEL sends none.
27 December 2026.

This counts warnings from the forecasts of the [declared test](kev-30-days-result.md): the logistic regression, refitted each month, on
127,230 CVEs published from July 2025 to November 2026, of which CISA listed 134 on day 2 to 30. A warning is a new CVE whose
forecast probability reaches the threshold. It is right if CISA listed the CVE in that time.

| Threshold | Warnings a week | Right | Share of the listings found |
| --- | --- | --- | --- |
| 0.3% | 281 | 93 of 20,384 | 69% |
| 0.5% | 153 | 66 of 11,128 | 49% |
| 1% | 56 | 34 of 4,039 | 25% |
| 2% | 15 | 15 of 1,109 | 11% |
| 3% | 4 | 5 of 282 | 4% |
| 5% | 0.6 | 3 of 41 | 2% |

Since EPSS v5 in June 2026 there have been about twice as many warnings a week at the same threshold, or more, and a smaller share of
them was right up to 2%.

## What it means
- **Few warnings and useful ones exclude each other here.** Four a week would be right once in three months and miss 96% of the listings.
- The forecasts are better at [**ordering a reading list**](kev-reading-list-result.md) than at raising an alarm: the 5% ranked highest hold 36% of the later
  listings, against 20% for raw EPSS. Fewer than 1 in 100 of those CVEs is listed.
- Better warnings need a signal that this model lacks, such as reports of exploitation from others than CISA.

## How far to trust it
- This was counted after the test, on months that are used up. It describes the past and proves nothing about a new threshold.
- 134 listings are few, and the rows with 3 or 5 right warnings say little more than "rarely".
- A listing is CISA's decision. A CVE without one may still be exploited, so some "wrong" warnings may have been worth reading.

## Reproduce it
```sh
cd backend
uv run sentinel-research warnings kev30.csv.gz
```

The dataset is built as described [there](kev-30-days-result.md#reproduce-it). Every figure is in
[the result file](results/kev-warnings-2026-12-27.json).
