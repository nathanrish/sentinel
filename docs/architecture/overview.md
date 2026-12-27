# System overview

SENTINEL is a modular monolith. One Python package is deployed as two processes that share a PostgreSQL
database and a snapshot store.

```mermaid
flowchart LR
  src[Public sources] --> worker
  subgraph backend [Python package: sentinel]
    worker[Worker: scheduled collectors]
    api[API: HTTP, writes only by role]
  end
  worker --> snap[(Snapshot store: raw payloads)]
  worker --> db[(PostgreSQL)]
  api --> db
  web[Web app: React] --> api
  user[Analyst] --> web
```

## Modules

| Module | Owns | Milestone |
| --- | --- | --- |
| `platform` | Settings, database sessions, logging | M0 |
| `provenance` | Sources, runs, raw records, events, entities, evidence, snapshots, backups | M0 |
| `accounts` | People, roles, sessions, sign-in with Google, the audit log | M1 |
| `ingestion` | HTTP fetching, source adapters, collection use cases | M0 |
| `intelligence` | Vulnerabilities and their queries | M0 |
| `forecasting` | Datasets, models, [which model serves](../adr/043-model-registry.md), the prediction ledger, scoring | M0 |
| `scenarios` | Defensive scenarios with stated assumptions, the planner ([ADR-034](../adr/034-scenarios.md)) and tabletop exercises ([ADR-036](../adr/036-tabletop-exercises.md)) | M3 |
| `api` | HTTP routes and response contracts | M0 |
| `worker` | Scheduling and the command line | M0 |
| `research` | Training and testing models from public archives, apart from the running application ([ADR-032](../adr/032-research-outside-the-application.md)) | M2 |
| `quantum` | SENTINEL Q: standards, deadlines and exposed algorithms ([ADR-037](../adr/037-quantum-exposure.md)) | M4 |
| `lab` | The research lab: the sandbox for untrusted code ([ADR-039](../adr/039-lab-sandbox.md)), the evaluator and the experiment records ([ADR-040](../adr/040-experiments.md)), and agents that propose candidates ([ADR-042](../adr/042-research-agents.md)) | M5 |

## Dependency rules

`api`, `worker` and `research` are the outer layer. They may use any other module, but not each other. Dependencies then point one way:

```text
api, worker, research  >  ingestion, forecasting, scenarios, quantum, lab  >  intelligence  >  provenance, accounts  >  platform
```

Files named `domain.py` hold business rules and import no framework, database or HTTP library.
`import-linter` checks both rules in CI.

## How a fact is stored

1. A collector fetches a payload, and the exact bytes go to the snapshot store under their SHA-256.
2. A **source run** records the attempt, its result and the snapshot used.
3. Each entry becomes a **raw record**, unique by source, record ID and content hash. It is never changed.
4. A new or changed raw record creates an **event**, which is never changed either.
5. **Evidence** ties the event to its raw record and public link.
6. **Projections**, such as the current KEV list, are updated in the same transaction. They can be rebuilt.

Steps 3 to 6 share one transaction, so a failed run leaves no partial data.

The CVE List, EPSS, ATT&CK and NVD are exceptions. The CVE List is too large to keep in every version, so it is
stored as a projection with the hash of each record and a link to the official one. [ADR-018](../adr/018-cve-list-storage.md) explains why.
EPSS is stored as current scores and a list of changes, as [ADR-019](../adr/019-epss-storage.md) explains.
ATT&CK is stored by release, with evidence for each relationship, as [ADR-020](../adr/020-attack-releases.md) explains.
Of NVD only its own current analysis is stored, as [ADR-022](../adr/022-nvd-supplement.md) explains.

Vendors and products of exploited CVEs are drawn from these records after each collection. Different names for the
same one are merged by rules and reviewed decisions, as [ADR-025](../adr/025-entity-resolution.md) explains.
