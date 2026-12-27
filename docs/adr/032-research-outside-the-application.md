# ADR-032: Models are trained outside the application

**Status:** Accepted, 27 December 2026

## Context
M2 trains models on about 230,000 CVEs as they were on their second day. The hosted database has no room for
that history, a hosted run ends after 300 seconds, and training libraries would add hundreds of megabytes to an image that
only serves results.

## Decision
- **Training runs on a developer's machine or in CI**, from public archives. Its commands need no database.
- A run reads a **dataset file** whose SHA-256 is stored with the result. Two runs on one file with one seed give the
  same predictions.
- **Every input carries the time from which it was available.** A build fails if an input is newer than the cutoff.
- scikit-learn and its dependencies are in a separate dependency group, `research`. The API and the worker cannot
  import them, which the module check enforces.
- **The test is declared before the first model** and pushed to GitHub, as in the
  [protocol for KEV within 30 days](../research/kev-30-days-protocol.md).
- Only a model that wins its declared test reaches the application. It is exported as plain numbers, which the
  application evaluates itself.

## Consequences
- The hosted application stays as small as it is, and a result can be reproduced without an account.
- A model that cannot be written as plain numbers needs a new decision.
- Building the dataset downloads several gigabytes. The dataset itself is not in the repository.

## Alternatives
- Training in the worker. It exceeds the time, memory and storage of the free hosting.
- An experiment platform such as MLflow. It is useful once several models compete, which M5 covers.
