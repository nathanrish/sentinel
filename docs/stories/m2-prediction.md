# M2 stories: prediction

Gate: a candidate beats its baseline and EPSS on the metric declared in advance, or the negative result is written up.

The metric, test period and models are declared in [the protocol](../research/kev-30-days-protocol.md). The logistic
regression won it ([result](../research/kev-30-days-result.md)). Training runs outside the application ([ADR-032](../adr/032-research-outside-the-application.md)).

### P1-01 Per-CVE target
**Status:** Done

As a researcher, I want the probability that a CVE enters KEV within 30 days of publication, judged at the end of the day after it, so that forecasts support prioritisation.

| Case | Level | Given, when, then |
| --- | --- | --- |
| P1-01.1 | unit | Given a CVE published under 30 days ago and not in KEV, when labelled, then its outcome is pending and not negative |
| P1-01.2 | unit | Given a CVE already in KEV at the cutoff, when the dataset is built, then it is excluded |
| P1-01.3 | contract | Given a feature retrieved after the cutoff, when the dataset is built, then the build fails |
| P1-01.4 | contract | Given a record that changed after the cutoff, when the dataset is built, then the version of the cutoff is used |
| P1-01.5 | unit | Given a day without an archive, when the dataset is built, then its CVEs are left out and counted |
| P1-01.6 | unit | Given the same archives, when built twice, then the dataset has the same SHA-256 |

### P2-01 EPSS comparison
**Status:** Done

As a researcher, I want EPSS as the benchmark, so that a new model must earn its place.

| Case | Level | Given, when, then |
| --- | --- | --- |
| P2-01.1 | contract | Given a cutoff, when EPSS is read, then the score published on or before that date is used |
| P2-01.2 | unit | Given a different EPSS horizon, when compared, then ranking and calibrated results are reported separately |
| P2-01.3 | unit | Given an EPSS model change in the test period, when reported, then results are split at the change |

### P3-01 Statistical candidates
**Status:** Done

As a researcher, I want logistic and boosted-tree models, so that simple methods are tried first.

| Case | Level | Given, when, then |
| --- | --- | --- |
| P3-01.1 | unit | Given a fixed seed and snapshot, when trained twice, then predictions are identical |
| P3-01.2 | unit | Given a rolling test, when scored, then Brier, log loss, calibration and precision at k have 95% intervals |
| P3-01.3 | unit | Given a source outage in the inputs, when scored, then performance under missing data is reported |
| P3-01.4 | unit | Given a training month, when a model is fitted, then only CVEs whose outcome was known by its start are used |
| P3-01.5 | unit | Given the test period, when candidates are compared, then the declared metric and interval decide, with and without SSVC |

### P4-01 Event-timing models
**Status:** Planned

As a researcher, I want Hawkes and then neural Hawkes models tested, so that added complexity is justified by evidence.

| Case | Level | Given, when, then |
| --- | --- | --- |
| P4-01.1 | unit | Given simulated data with known parameters, when a Hawkes model is fitted, then they are recovered within tolerance |
| P4-01.2 | integration | Given the weekly target, when compared with the M0 baseline, then the same backtest and metric are used |
| P4-01.3 | manual | Given a candidate that does not win, when the trial ends, then its negative result is published |

### P5-01 Calibration and drift monitor
**Status:** Planned

As an analyst, I want calibration tracked, so that a degrading model is noticed.

| Case | Level | Given, when, then |
| --- | --- | --- |
| P5-01.1 | integration | Given 26 weeks with coverage under 70%, when checked, then the forecast is marked degraded |
| P5-01.2 | ui | Given a reliability chart, when shown, then each bin gives its sample size |
