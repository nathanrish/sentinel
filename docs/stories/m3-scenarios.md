# M3 stories: causal and scenario analysis

Gate: each result lists its assumptions and shows how far it moves when they change.

### C1-01 Assumption register
**Status:** Done

As an analyst, I want assumptions recorded, so that a scenario can be challenged.

| Case | Level | Given, when, then |
| --- | --- | --- |
| C1-01.1 | integration | Given a scenario without a causal graph or stated assumptions, when saved, then it is refused |
| C1-01.2 | integration | Given a changed assumption, when saved, then a new scenario version is created |
| C1-01.3 | integration | Given a saved version, when it is changed in the database, or saved again without a change or from an old version, then this is refused |
| C1-01.4 | integration | Given a stranger, when scenarios are read, or a viewer, when one is saved, then this is refused |

### C2-01 Effect estimation
**Status:** Done

As a researcher, I want identified effects only, so that correlation is not sold as cause.

| Case | Level | Given, when, then |
| --- | --- | --- |
| C2-01.1 | unit | Given simulated data with a known effect, when estimated, then the interval contains it |
| C2-01.2 | unit | Given an effect the graph cannot identify, when requested, then the tool declines and says why |
| C2-01.3 | unit | Given an estimate, when reported, then a sensitivity analysis for hidden confounding is included |

### C3-01 Defensive planner
**Status:** Done

As a defender, I want to compare patching, segmentation and monitoring, so that effort goes where it helps.

| Case | Level | Given, when, then |
| --- | --- | --- |
| C3-01.1 | unit | Given a small problem with a known best answer, when solved, then that answer is returned |
| C3-01.2 | unit | Given constraints that cannot be met, when solved, then it says so and names them |
| C3-01.3 | ui | Given a result, when shown, then it is labelled a scenario and not a forecast |
| C3-01.4 | unit | Given a result, when an assumption goes to either end of its range, then the result says which plan is best then and what keeping the first one costs |
| C3-01.5 | ui | Given a result, when shown, then every assumption is listed with what changes at both ends of its range |
| C3-01.6 | ui | Given limits that no combination meets, when shown, then the limits that clash are named and no plan is shown |
| C3-01.7 | ui | Given the example, when shown, then it says that its numbers are made up |

### C4-01 Abstract tabletop simulator
**Status:** Done

As a defender, I want abstract simulations, so that I can plan without attack instructions.

| Case | Level | Given, when, then |
| --- | --- | --- |
| C4-01.1 | unit | Given a fixed seed, when run twice, then results match |
| C4-01.2 | manual | Given every scenario template, when reviewed, then none contains operational attack steps |
| C4-01.3 | ui | Given an exercise, when shown, then it is labelled a scenario with made-up numbers and not a forecast |
| C4-01.4 | ui | Given one run, when played, then its events appear one by one, each new stage with its signs and questions |
| C4-01.5 | ui | Given an exercise, when shown, then every assumption is listed with the share of runs stopped in time at both ends of its range |
| C4-01.6 | ui | Given another course of events, when chosen, then its seed is in the address, so that a team can open the same one |
