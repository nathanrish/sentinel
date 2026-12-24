# Weekly KEV additions: the baseline model

**Question.** How many CVEs will CISA add to KEV in a given Monday-to-Sunday week in UTC?

**Model.** `kev-weekly-negbin13/1` is a negative binomial. Its mean is the average of the last 13 complete
weeks. Its spread comes from how far past weeks fell from that average, starting in January 2023.

**What it knows.** A forecast is issued before its week starts. The week before it is then still in progress,
so the newest count used is from two weeks before the target. The backtest keeps the same gap.

## Result

| Model | Log score | Mean error | Coverage of the 80% interval |
| --- | --- | --- | --- |
| `kev-weekly-negbin13/1` | 2.688 | 2.99 | 86.4% |
| Poisson with the same mean | 3.007 | 2.99 | 66.0% |

103 weeks were tested, 30 December 2024 to 20 December 2026. Lower log scores and errors are better. The log
score difference is -0.319, with a 95% interval from -0.637 to -0.0003 (Diebold-Mariano, Newey-West errors).

## How far to trust it

- The gain over Poisson is in the spread, not in the expected count. The two share the same mean.
- The interval on the difference only just excludes zero.
- The 13-week window was chosen after trying others on the same weeks, so the scores are slightly
  flattering. Only the forecasts in the ledger are a clean test.
- The intervals run wide: they hold 86% of results, not 80%.
- The history is dated by CISA's `dateAdded` in today's catalogue. Entries that CISA has since removed or
  re-dated are not visible. SENTINEL records such changes from its first collection onwards.
- Weeks before 2023 are left out, because CISA was loading old CVEs in bulk.

## Reproduce it

```sh
cd backend
uv run sentinel backtest tests/contract/fixtures/kev-2026-12-23.json.gz
```

It needs no database or network. A test fails if the numbers change.
