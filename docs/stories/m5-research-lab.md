# M5 stories: AI research lab

Gate: the lab reproduces a known result and rejects a deliberately weak model.

### L1-01 Sandboxed execution
**Status:** Done

As a maintainer, I want generated code isolated, so that it cannot harm the platform.

| Case | Level | Given, when, then |
| --- | --- | --- |
| L1-01.1 | integration | Given sandboxed code, when it opens a network connection, then it fails |
| L1-01.2 | integration | Given sandboxed code, when it reads host files, environment or credentials, then nothing is exposed |
| L1-01.3 | integration | Given code past its time, memory or process limit, when it runs, then it is stopped and recorded |
| L1-01.4 | integration | Given a program and its files, when it runs, then its output, errors, exit code and exact image are recorded, and a broken sandbox is never taken for a result |

### L2-01 Experiment record
**Status:** Done

As a researcher, I want complete experiment records, so that results can be repeated.

| Case | Level | Given, when, then |
| --- | --- | --- |
| L2-01.1 | integration | Given an experiment without a metric, baseline and failure criterion, when submitted, then it is refused |
| L2-01.2 | integration | Given a finished experiment, when edited, then the edit is refused |
| L2-01.3 | integration | Given a record, when rerun, then its metrics match within the stated tolerance |

### L3-01 Research agents
**Status:** Done

As a researcher, I want agents to propose and implement models, so that more ideas are tested.

| Case | Level | Given, when, then |
| --- | --- | --- |
| L3-01.1 | integration | Given feed text containing instructions, when an agent reads it, then none of them has an effect, even if the language model obeys |
| L3-01.2 | integration | Given a spent budget, when an agent continues, then it is stopped |
| L3-01.3 | unit | Given the model provider, when changed, then only its adapter changes, and an open-weight model is supported |
| L3-01.4 | integration | Given a rejected candidate, when the agent goes on, then it sees the result, and every candidate is on record |
| L3-01.5 | integration | Given a language model whose training data reach into the test period, when it proposes, then its experiment is marked |

### L4-01 Independent evaluator
**Status:** Done

As a maintainer, I want evaluation separate from authorship, so that no agent grades itself.

| Case | Level | Given, when, then |
| --- | --- | --- |
| L4-01.1 | integration | Given a candidate, when evaluated, then its author cannot see or change the held-out data |
| L4-01.2 | integration | Given a model with deliberate leakage, when evaluated, then it is rejected |
| L4-01.3 | integration | Given a deliberately weak model, when evaluated, then it is rejected and recorded |
| L4-01.4 | integration | Given earlier experiments on the same outcomes, when another is evaluated, then they are counted and it needs clearer evidence |

### L5-01 Model registry and promotion
**Status:** Done

As a maintainer, I want human-approved promotion, so that people stay accountable.

| Case | Level | Given, when, then |
| --- | --- | --- |
| L5-01.1 | integration | Given an agent identity, when it requests promotion, then it is refused |
| L5-01.2 | integration | Given a promoted model, when rolled back, then the earlier version serves the next forecast |
| L5-01.3 | integration | Given a promotion, when the database is told to change or delete it, then it refuses |
| L5-01.4 | integration | Given a promotion decided on an outdated view, when it is sent, then it is refused |
| L5-01.5 | integration | Given a model change, when days are checked for gaps, then no day counts as missed because another model forecast it |
| L5-01.6 | ui | Given an analyst, when they open the models, then they see which one serves, who decided it and why, and no way to change it |
| L5-01.7 | ui | Given an administrator, when they promote a model or go back to an earlier one, then the page needs a reason and shows the result |
| L5-01.8 | ui | Given a promotion that the server refuses, when it answers, then the page says why and shows the current state |

### L6-01 Lab workspace
**Status:** Done

As a researcher, I want to compare experiments, so that I can decide what to try next.

| Case | Level | Given, when, then |
| --- | --- | --- |
| L6-01.1 | ui | Given rejected experiments, when the list opens, then they are shown beside successful ones |
| L6-01.2 | ui | Given two experiments on different data, when compared, then a warning says they are not comparable |
| L6-01.3 | integration | Given an analyst, when they ask for the experiments, then rejected and unfinished ones are among them |
| L6-01.4 | integration | Given two experiments, when listed, then their comparison keys are equal only for one metric on the same outcomes |
| L6-01.5 | integration | Given a viewer, when they ask for the experiments, then they are refused |
| L6-01.6 | integration | Given a candidate, when it is submitted, then it has a short title that tells it from others |
| L6-01.7 | ui | Given an author who may have known the outcomes, or a repetition that disagrees, when the experiment is shown, then a warning says so |
| L6-01.8 | ui | Given an experiment, when it opens, then its declaration, its runs and its program are shown |
| L6-01.9 | ui | Given no experiments, when the list opens, then it says how one gets there |
| L6-01.10 | ui | Given two experiments on the same outcomes, when compared, then a chart and a table show their gains with the intervals |
