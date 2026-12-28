# M6 stories: ORACLE

Gate: the combined forecast beats its best single model on at least 26 weeks of live results.

### O1-01 Combined forecasts
**Status:** In progress

A combination of four models lost its [declared test](../research/kev-stacking-result.md), so none is in the application.
O1-01.2 and the stories on disagreement (O2-01) wait until a combination wins, and so does the gate above. That needs a member
that knows something else than past counts.

As an analyst, I want models combined, so that forecasts are more reliable than any one model.

| Case | Level | Given, when, then |
| --- | --- | --- |
| O1-01.1 | unit | Given stacking weights, when learned, then only out-of-fold, time-ordered predictions are used |
| O1-01.2 | integration | Given an unavailable member model, when a forecast is due, then the fallback is used and recorded |
| O1-01.3 | integration | Given the weekly target, when a combination is tested, then the baseline's weeks and metric are used |
| O1-01.4 | manual | Given a combination that does not win, when the trial ends, then its negative result is published |

### O2-01 Model disagreement
**Status:** Planned

As an analyst, I want disagreement surfaced, so that I know when to look closer.

| Case | Level | Given, when, then |
| --- | --- | --- |
| O2-01.1 | integration | Given members that differ beyond the threshold, when a forecast is issued, then it is flagged for review |
| O2-01.2 | ui | Given a flagged forecast, when opened, then each member forecast is shown |

### O3-01 Early warnings
**Status:** In progress

The [past record](../research/kev-warnings-result.md) says that 98 of 100 warnings or more would have been wrong, so none are sent. O3-01.2
waits for a model whose warnings are worth acting on.

As a security team, I want few and useful alerts, so that they are acted on.

| Case | Level | Given, when, then |
| --- | --- | --- |
| O3-01.1 | unit | Given a threshold, when set, then its past alert rate and precision are shown first |
| O3-01.2 | integration | Given a stale source or degraded model, when a threshold is crossed, then the alert says so or is held back |

### O4-01 Timeline replay
**Status:** Done

As a researcher, I want to replay a past date, so that I can prove a forecast was made in advance.

| Case | Level | Given, when, then |
| --- | --- | --- |
| O4-01.1 | integration | Given a past date, when replayed, then only data retrieved by then is shown |
| O4-01.2 | e2e | Given a scored forecast, when replayed, then the evidence it used can be opened |
| O4-01.3 | integration | Given a forecast, when its evidence is asked for, then the kept file gives the same counts and the same forecast again |
| O4-01.4 | integration | Given a forecast, when its evidence is downloaded, then the bytes have the recorded SHA-256 |
| O4-01.5 | integration | Given a kept file that was changed or lost, when the evidence is asked for, then SENTINEL says so |
| O4-01.6 | ui | Given a past moment, when it is replayed, then a forecast without a result by then says so and no later result is shown |
| O4-01.7 | ui | Given a replay, when it is shown, then it says which sources it cannot show as they were |
| O4-01.8 | ui | Given evidence that differs, is lost or comes from an earlier model, when it is shown, then the page says which |

### O5-01 Daily reading list
**Status:** Done

As an analyst, I want the new CVEs of each day in the order in which they deserve my time, so that I read the likely ones first.

| Case | Level | Given, when, then |
| --- | --- | --- |
| O5-01.1 | integration | Given a day's forecasts, when its list is made, then it holds the 5% with the highest ones, the highest first |
| O5-01.2 | integration | Given a stranger or a viewer, when they ask for the list, then it is refused |
| O5-01.3 | integration | Given a list, when shown, then what such lists found in the past stands beside it, and no probability does |
| O5-01.4 | integration | Given days whose day 30 has passed, when the list is shown, then it says how many listed CVEs its own lists and EPSS held |
| O5-01.5 | integration | Given a day without a forecast, when the list is shown, then the day is named with the reason |
| O5-01.6 | unit | Given past forecasts, when the lists are tested, then the rule of the application is used, and EPSS gets lists of the same length |
| O5-01.7 | ui | Given an analyst, when they open the list, then each day shows its CVEs in reading order, and those that KEV holds by now say so |
| O5-01.8 | ui | Given the list, when it is shown, then how many later listings such lists held and missed stands above it, and no probability is on the page |
| O5-01.9 | ui | Given a day without a list or a CVE without its record yet, when the page is shown, then it says so |
| O5-01.10 | ui | Given a stranger or a viewer, when they open the page, then they learn who may read it, and the menu does not offer it |
