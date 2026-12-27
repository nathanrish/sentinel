# Do KEV additions trigger each other: the result

**No gain. The [baseline](kev-weekly-baseline.md) stays.** The [test](kev-hawkes-protocol.md) was declared, and the code
committed, before the first run on 27 December 2026.

| Model | Log score | Mean error | Coverage of the 80% interval |
| --- | --- | --- | --- |
| `kev-weekly-negbin13/1`, the baseline | **2.688** | 2.99 | 86.4% |
| Hawkes, negative binomial (candidate) | 2.716 | 3.01 | 85.4% |
| Hawkes, Poisson (variant) | 3.044 | 3.01 | 67.0% |

103 weeks were tested. Lower log scores and errors are better.

| Against the baseline | Difference in log score | 95% interval |
| --- | --- | --- |
| Hawkes, negative binomial | +0.028 | -0.026 to 0.082 |
| Hawkes, Poisson | +0.356 | -0.017 to 0.729 |

The candidate needed an interval wholly below zero. A neural Hawkes model was to be tried only in that case, so **none
was trained**.

## What the fitted model says
Fitted to every week, the candidate has 0.78 additions caused by each addition, after 52 days on average. That is
more likely a level that rises and falls slowly than one addition setting off the next: a moving average over 13 weeks
says about the same with one parameter. CISA adds CVEs in batches, on working days, which the model covers by its daily
spread and not by triggering.

## How far to trust it
- 103 weeks show only large differences. The result does not prove that triggering is absent, only that it does not
  help this forecast.
- The baseline's window was chosen on the same weeks, which favours it a little.
- Only the total per week was tested. Additions could still trigger each other within one vendor or product.

## Reproduce it
```sh
cd backend
uv run sentinel-research hawkes tests/contract/fixtures/kev-2026-12-23.json.gz
```

It takes less than a minute and needs no network. [Every figure](results/kev-hawkes-2026-12-27.json).
