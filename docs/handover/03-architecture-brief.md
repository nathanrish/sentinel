# Architecture Working Brief

## Initial architecture decision
Start with a modular monolith: React/TypeScript frontend, FastAPI backend, PostgreSQL, scheduled Python collectors, and a separately sandboxed research runner. Use Redis and object storage only when justified by deployment and workload requirements.

## Main bounded contexts
- Ingestion: source adapters, rate limiting, retries, schema validation, raw snapshots.
- Intelligence: canonical events, entity resolution, relationships, evidence, vulnerability enrichment.
- ORACLE: forecast targets, feature pipelines, model inference, calibration, prediction ledger.
- SENTINEL Q: cryptographic inventory, standards catalogue, PQC readiness, migration planning.
- SENTINEL LAB: hypotheses, experiments, isolated execution, evaluation, model registry.
- Platform: identity, RBAC, audit, configuration, observability.

## Architecture rules
1. Keep raw source payloads separate from normalised records.
2. Preserve source identifiers and retrieval timestamps.
3. Make ingestion idempotent.
4. Version schemas, features, models, and experiments.
5. Use chronological validation for forecasting.
6. Separate model inference from LLM narrative generation.
7. Never let research agents access production secrets or deploy models.
8. Do not add distributed infrastructure until measured scale requires it.

See the master handover packet for the full architecture, data model, API contracts, security design, and ADRs.
