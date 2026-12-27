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

### P1-02 Forecasts for new CVEs
**Status:** Done

As a researcher, I want the winning model to forecast each day's new CVEs before their outcome, so that its numbers are tested on data that nobody has seen. No screen or API shows them until they have proved themselves.

| Case | Level | Given, when, then |
| --- | --- | --- |
| P1-02.1 | unit | Given a trained model, when it is exported and evaluated without scikit-learn, then every probability is the same |
| P1-02.2 | integration | Given a day whose files are complete, when the update runs, then each of its new CVEs has one forecast, from what was known at the cutoff |
| P1-02.3 | integration | Given an issued day, when the update runs again or a row is changed, then the forecasts stay as they were |
| P1-02.4 | integration | Given files that are missing or KEV that is out of date, when 12 hours have passed since the cutoff, then the day is recorded as withheld, with the reason, and is never forecast later |
| P1-02.5 | integration | Given a day whose day 30 has passed, when KEV is next collected, then the model, calibrated EPSS and the base rate are scored on the same CVEs |
| P1-02.6 | integration | Given a day whose day 30 has not passed, when the update runs, then it is not scored |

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
**Status:** Done

As an analyst, I want calibration tracked, so that a degrading model is noticed.

| Case | Level | Given, when, then |
| --- | --- | --- |
| P5-01.1 | integration | Given 26 weeks with coverage under 70%, when checked, then the forecast is marked degraded |
| P5-01.2 | ui | Given a reliability chart, when shown, then each bin gives its sample size |
| P5-01.3 | integration | Given fewer than 26 scored weeks, or 26 with coverage of 70% or more, when checked, then the forecast is not marked degraded, and too few weeks are named as such |
| P5-01.4 | unit | Given counts drawn from the forecasts themselves, when sorted into bins, then the bins fill evenly, and a biased forecast fills one side |
| P5-01.5 | ui | Given a degraded forecast, when shown, then a warning stands beside its range |
| P5-01.6 | ui | Given too few scored weeks, when shown, then the page says that they are too few to judge the model, and does not call it reliable |
