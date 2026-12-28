# Development guide

## Run the whole system

You need Docker with Compose.

```sh
cp .env.example .env      # then set a password in it
docker compose up --build --wait
```

Open <http://localhost:8080>. The worker collects the KEV catalogue when it starts, and then every six hours.
After each collection it scores finished weeks, issues the forecast for next week and updates
ATT&CK, the CVE List, EPSS and NVD.

The first load of the CVE List downloads 700 MB and takes several minutes. The database then grows to about
700 MB. NVD limits how fast it may be read, so its first load takes 25 minutes.

Set `SENTINEL_ATTACK_ENABLED`, `SENTINEL_MAPPINGS_ENABLED`, `SENTINEL_ACTORS_ENABLED`, `SENTINEL_CVE_ENABLED`,
`SENTINEL_EPSS_ENABLED`, `SENTINEL_NVD_ENABLED` and `SENTINEL_NEW_CVE_FORECASTS_ENABLED` to `false` to work with KEV alone, or `SENTINEL_CVE_DETAIL_DAYS=90` for a database half that size.

## Develop

You need [uv](https://docs.astral.sh/uv/), Node.js 22 or later, PostgreSQL 16 or later, and Make.

```sh
make setup
export SENTINEL_DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/sentinel
export TEST_DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/postgres

cd backend
uv run alembic upgrade head
uv run sentinel collect kev
uv run uvicorn --factory sentinel.api.app:create_app --reload

cd frontend               # in a second terminal
npm run dev
```

The tests create and drop their own database, so the `TEST_DATABASE_URL` user must be a superuser of a
development server. Never point it at a production server.

| Command | Does |
| --- | --- |
| `make check` | Formatting, lint, types, boundaries, tests, build, stories and licences |
| `make e2e` | The browser test, against a recorded catalogue and without the network |
| `make api-types` | Updates the frontend's types after an API change |

On Windows, use WSL or run the commands in the [Makefile](../../Makefile) by hand.

## Commands

`uv run sentinel <command>`, or `docker compose exec worker sentinel <command>`:

| Command | Does |
| --- | --- |
| `run` | Starts the worker |
| `update` | Collects every source and updates the forecast, once. For hosts that schedule commands |
| `collect kev`, `collect attack`, `collect mappings`, `collect actors`, `collect certificates`, `collect cve`, `collect epss`, `collect nvd` | Collects one source once |
| `vendors` | Matches the names of vendors and products again, also after a change in `name_decisions.py` |
| `forecast` | Scores finished weeks and issues the next forecast, if it is due |
| `correct-forecast <id> "<explanation>"` | Attaches a correction to a forecast, which itself stays unchanged |
| `alerts` | Lists sources and backups that are out of date or failing, and exits with 1 if there are any |
| `backup` | Stores a backup now, in the place that `SENTINEL_BACKUP_STORE` names |
| `move-database` | Copies everything to `SENTINEL_NEW_DATABASE_URL`, once |
| `verify` | Checks that every stored payload is there and intact |
| `backtest <file>` | Tests the model on a KEV catalogue file |

## Research

`uv run sentinel-research <command>` trains and tests models outside the application, without a database
([ADR-032](../adr/032-research-outside-the-application.md)):

| Command | Does |
| --- | --- |
| `download <directory> --last <day>` | Gets the daily archives since July 2023, about 4.5 GB, and the KEV catalogue |
| `build <directory> <dataset> --last <day>` | Builds the dataset of KEV within 30 days. Takes a few minutes |
| `hawkes <catalogue>` | Tests whether KEV additions trigger each other, against the weekly baseline |
| `test <dataset>` | Runs the declared test and prints every figure as JSON. Takes about 20 minutes |
| `export <dataset> <version>` | Trains the logistic regression on every finished day and prints it as JSON for `forecasting/trained`. A new model needs a new version |

## Settings

| Variable | Default | Meaning |
| --- | --- | --- |
| `SENTINEL_DATABASE_URL` | none, required | Starts with `postgresql://` or `postgresql+psycopg://` |
| `SENTINEL_NEW_DATABASE_URL` | none | During a [move](../operations/runbook.md#move-to-another-database), the new database, used in place of the one above |
| `SENTINEL_API_USES_READER_ROLE` | `false` | Whether the API uses a database role that may only read. See the [runbook](../operations/runbook.md#limit-the-api-to-reading) |
| `SENTINEL_SNAPSHOT_STORE` | `directory` | `directory` or `database`: where raw payloads are kept |
| `SENTINEL_SNAPSHOT_DIR` | `var/snapshots` | The directory for them |
| `SENTINEL_BACKUP_STORE` | `none` | `none`, `directory` or `vercel-blob`: where [daily backups](../operations/runbook.md#daily-backups) go |
| `SENTINEL_BACKUP_DIR` | `var/backups` | The directory for them |
| `SENTINEL_BACKUP_STALE_AFTER` | `PT48H` | Age at which a missing backup raises an alert |
| `SENTINEL_KEV_URL` | CISA's GitHub mirror | The KEV catalogue in JSON |
| `SENTINEL_KEV_INTERVAL` | `PT6H` | Time between collections |
| `SENTINEL_KEV_STALE_AFTER` | `PT24H` | Age at which the data is shown as out of date |
| `SENTINEL_ATTACK_ENABLED` | `true` | Whether `run` and `update` collect ATT&CK |
| `SENTINEL_MAPPINGS_ENABLED` | `true` | Whether `run` and `update` collect the mappings of KEV to ATT&CK |
| `SENTINEL_MAPPINGS_URL` | The edition of 28 July 2025 | The file of mappings. A new edition has a new address |
| `SENTINEL_ACTORS_ENABLED` | `true` | Whether `run` and `update` collect MISP's list of threat actors |
| `SENTINEL_ACTORS_URL` | Version 365 | The list of threat actors, at a fixed commit |
| `SENTINEL_CERTIFICATES_ENABLED` | `true` | Whether `run` and `update` collect abuse.ch's SSL Blacklist |
| `SENTINEL_CVE_ENABLED` | `true` | Whether `run` and `update` collect the CVE List |
| `SENTINEL_CVE_DETAIL_DAYS` | none | CVEs published longer ago keep no description, products detail, references or EPSS history, unless they are in KEV |
| `SENTINEL_CVE_DATABASE_LIMIT_MB` | none | Database size at which CVE, EPSS and NVD collection stop, and no new ATT&CK release is loaded |
| `SENTINEL_EPSS_ENABLED` | `true` | Whether `run` and `update` collect EPSS |
| `SENTINEL_EPSS_BACKFILL_DAYS` | `90` | Days of EPSS history that the first collection reads |
| `SENTINEL_NVD_ENABLED` | `true` | Whether `run` and `update` collect NVD |
| `SENTINEL_NEW_CVE_FORECASTS_ENABLED` | `true` | Whether `run` and `update` forecast which new CVEs enter KEV within 30 days. Nothing shows these forecasts yet ([ADR-033](../adr/033-forecasts-for-new-cves.md)) |
| `SENTINEL_LOG_LEVEL` | `INFO` | Log level |
| `SENTINEL_GOOGLE_CLIENT_ID`, `SENTINEL_GOOGLE_CLIENT_SECRET` | none | The app at Google that people sign in with. Without them there is no sign-in |
| `SENTINEL_PUBLIC_URL` | none | Where people open the site, without a slash at the end. Needed for sign-in |
| `SENTINEL_FIRST_ADMINISTRATOR` | none | The Google address of the person who becomes administrator while there is none |

### Set up sign-in

1. In the [Google Cloud console](https://console.cloud.google.com/auth/overview), create a project. Under "Google Auth
   Platform", press "Get started", and choose "External" as the audience. No review by Google is needed.
2. Under "Clients", create one of the type "Web application". Its authorised redirect address is the site's address
   followed by `/api/v1/sign-in/google`, letter for letter.
3. Put the client's ID and secret, the site's address and the first administrator in the four settings above.
4. The first administrator turns on [2-Step Verification](https://myaccount.google.com/security) and signs in.

## Hosted deployment

The site is at <https://sentinel-kev.vercel.app>. A push to `main` deploys it to Vercel.
[ADR-017](../adr/017-free-hosting.md) explains the setup. The Vercel project needs these variables, for production
only:

| Variable | Value |
| --- | --- |
| `SENTINEL_DATABASE_URL` | Supabase's session pooler, port 5432, with `?sslmode=require`. The transaction pooler breaks the collection lock |
| `SENTINEL_SNAPSHOT_STORE` | `database` |
| `SENTINEL_KEEP_CONNECTIONS` | `false`. The session pooler allows 15 connections, and idle API instances would hold them all |
| `SENTINEL_CVE_DETAIL_DAYS` | `90`, as [ADR-018](../adr/018-cve-list-storage.md) explains |
| `SENTINEL_CVE_DATABASE_LIMIT_MB` | `450`. Supabase makes a free database read-only at 500 MB |
| `SENTINEL_EPSS_BACKFILL_DAYS` | `200`, which includes the model change of June 2026 |

Sign-in also needs the four settings above. Keep Vercel Authentication set to "All Deployments": reading needs no
account.

## Change the database

```sh
uv run alembic revision --autogenerate --rev-id 0003 -m "what changes"
```

Read the generated file before using it. A new append-only table also needs the `append_only` trigger, as in
migration 0001.

TypeScript stays on version 5 because `openapi-typescript` does not support later versions yet.
