# ADR-043: A person promotes forecasting models, and rolls them back the same way

**Status:** Accepted, 27 December 2026

## Context
The research lab finds models that are better than the ones in use, some of them written by agents. Which model makes the
forecasts of SENTINEL has consequences for others, so a person has to answer for it.

## Decision
- **The registry is what the repository ships**: each trained model is a file with its version and the hash of its training data
  ([ADR-033](033-forecasts-for-new-cves.md)). It gets there through a reviewed pull request, and no agent can upload one.
- **An administrator promotes a shipped model** and gives a reason. The database keeps every promotion and refuses to change
  one. The newest promotion decides which model makes the next forecast. Without one, the first model does.
- **A rollback is a promotion** of an earlier model. It needs no deployment, and works from the next forecast on.
- **Agents cannot promote.** They have no account, the API asks for a signed-in administrator, and the database accepts no
  promotion without an account.
- The request names the model that it replaces. If somebody else changed it in the meantime, it is refused.
- Each day of publication gets one forecast, from the model that serves at that time. Gaps are counted across all models.

## Consequences
- **A program from the lab cannot be promoted directly.** Somebody has to turn it into a model file. In that review, an
  experiment that is [marked](042-research-agents.md) because its author may know the outcomes does not count as evidence.
  Nothing enforces that yet.
- One administrator is enough. A second person's approval would need a second administrator, and there is one today.
- The weekly forecast of KEV additions has one model in code and is not part of the registry.

## Alternatives
- MLflow or another model registry. One more service to run, for one kind of model and a handful of versions.
- Promotion by pull request alone. It says who approved, but a rollback would need a deployment.
