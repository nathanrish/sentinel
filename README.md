# SENTINEL Ω

An open-source, evidence-first cyber intelligence and forecasting research platform.

SENTINEL collects public vulnerability and threat data, keeps the origin of every claim, and issues
forecasts that are locked when made and scored afterwards. It is for defensive use only.

> **Status: early development.** See [the stories](docs/stories/README.md) for what is done and what is planned.

## How it fits together

One Python package runs as two processes, an API and a worker, with PostgreSQL and a React web app.

| Path | Contents |
| --- | --- |
| `backend/` | Python package `sentinel`, database migrations and tests |
| `frontend/` | React and TypeScript web application |
| `infra/` | Container images and deployment configuration |
| `docs/architecture/` | [System overview](docs/architecture/overview.md) and module rules |
| `docs/adr/` | [Architecture decisions](docs/adr/README.md) |
| `docs/stories/` | [Stories with test cases](docs/stories/README.md) |
| `docs/research/` | [How the forecast model was tested](docs/research/kev-weekly-baseline.md) |
| `docs/handover/` | The original product specification |

## Get started

See [the development guide](docs/development/guide.md).

## Contributing and security

Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request. Report vulnerabilities as
[SECURITY.md](SECURITY.md) describes, not in a public issue.

## Licence

[Apache License 2.0](LICENSE). Third-party data keeps its own terms, listed in [NOTICE](NOTICE).
