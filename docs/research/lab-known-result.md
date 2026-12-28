# Does the research lab reproduce a known result?

27 December 2026. **Yes.** The lab comes to the same conclusions as [the declared test](kev-30-days-result.md) of the same day,
and it rejects the weaker model by itself. [Both records](results/lab-kev-30-days-2026-12-27.json) are in the repository.

This is a check of the lab and no new finding about KEV: the test months were already used up by the first test.

| Candidate | Log loss in the lab | In the first test | Gain over the base rate, with its interval | Verdict |
| --- | --- | --- | --- | --- |
| Base rate, the baseline | 0.00830 | 0.00830 | | |
| [Logistic regression](../../backend/src/sentinel/research/candidates/logistic.py) | 0.00774 | 0.00763 | 0.00056 (0.00013 to 0.00104) | accepted |
| [Calibrated EPSS](../../backend/src/sentinel/research/candidates/calibrated_epss.py) | 0.00862 | 0.00862 | -0.00032 (-0.00077 to 0.00014) | not better |

- Both candidates ran as programs of their own in the sandbox, once for each of the 17 months, with [this
  declaration](lab/kev-30-days.json). The cases are 127,230 CVEs published from 1 July 2025 to 24 November 2026.
- The lab's logistic regression is a little weaker than the first one. It chooses its strength of regularisation by random
  parts of the training data instead of later ones, because a program in the lab sees no dates.
- The interval of the second candidate is wider than 95%, since it was the second attempt on the same outcomes.
- A repetition of the first experiment gave exactly the same metrics.
- **The first run in the lab came to another conclusion.** It trained the regression once, in July 2025, and for the 17 months after it
  the regression was no better than the base rate (gain -0.00018, from -0.00074 to 0.00044). The first test had trained it anew each month. The
  lab could not do that yet, so refits became part of every challenge. A model of KEV that is not trained again gets old.

## How to repeat it
```bash
make lab-image
cd backend
uv run sentinel-research lab submit --title "Logistic regression" src/sentinel/research/candidates/logistic.py \
  ../docs/research/lab/kev-30-days.json kev30.csv.gz --first 2025-07-01 --last 2026-11-24 --author "your name"
```
The dataset comes from `sentinel-research download` and `build`. `SENTINEL_DATABASE_URL` names the database for the record.
