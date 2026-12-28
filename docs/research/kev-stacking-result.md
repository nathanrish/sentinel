# Do combined forecasts of KEV beat the single model: the result

**No gain. The [baseline](kev-weekly-baseline.md) stays alone, and no combination is built.** The
[test](kev-stacking-protocol.md) was declared, and the code committed, before the first run on 27 December 2026.

| Model | Log score | Mean error | Coverage of the 80% interval |
| --- | --- | --- | --- |
| 13 weeks, the baseline | 2.688 | **2.99** | 86.4% |
| 4 weeks | 2.733 | 3.18 | 85.4% |
| 52 weeks | 2.733 | 3.03 | 82.5% |
| Hawkes | 2.716 | 3.01 | 85.4% |
| **Stacking (candidate)** | 2.703 | 3.05 | 86.4% |
| Equal weights (variant) | **2.687** | 3.00 | 87.4% |

103 weeks were tested. Lower log scores and errors are better.

| Against the baseline | Difference in log score | 95% interval |
| --- | --- | --- |
| Stacking | +0.015 | -0.014 to 0.043 |
| Equal weights | -0.001 | -0.042 to 0.040 |

The candidate needed an interval wholly below zero.

## What it says
- The learned weights moved between the baseline and the average of 52 weeks, and gave Hawkes nothing. Learning them from 25 to
  127 weeks cost more than it brought, since equal weights did better.
- All four members read the same counts, so they are wrong in the same weeks. **More models of the same history will not help.
  A new member needs other information**, such as the vulnerabilities published lately or their EPSS scores.

## How far to trust it
- 103 weeks show only large differences. The result does not prove that combining is useless.
- Equal weights could not win by the declared rule, and a difference of 0.001 would not have been one.

## Reproduce it
```sh
cd backend
uv run sentinel-research stacking tests/contract/fixtures/kev-2026-12-23.json.gz
```

Every figure is in [the result file](results/kev-stacking-2026-12-27.json).
