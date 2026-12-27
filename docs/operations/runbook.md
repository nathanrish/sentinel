# Operations

## See whether all is well

| Where | Shows |
| --- | --- |
| `GET /api/v1/alerts` | Each source that is out of date, was never collected, or failed last time, and a missing backup. Empty when all is well |
| `sentinel alerts` | The same on the command line. Exits with 1 if there is an alert |
| Sources page | The state, version and last failure of each source |

A source is out of date when its last success is older than `SENTINEL_KEV_STALE_AFTER`, 24 hours by default. A
worker or schedule that has stopped shows in the same way, because nothing succeeds any more.

## Read the logs

Every line is one JSON object. Lines of the API have a `request_id`, which is also in the `X-Request-ID` header
and in every error document. Lines of a worker have a `run_id`. During a collection it is the ID in
`GET /api/v1/sources/{id}/runs`. The line `request` gives the status and `duration_ms`. The line `collection ended`
gives the `result` and `duration_s`. Passwords in addresses and keys in queries are replaced with `***`.

## Back up and restore

A backup matters for what cannot be collected again: when SENTINEL first saw each KEV change, the issued forecasts
with their outcomes, and the original payloads. The CVE List, NVD, EPSS and ATT&CK can be collected again.

With `SENTINEL_SNAPSHOT_STORE=database`, one file holds everything:

```sh
pg_dump --format=custom --no-owner --no-privileges --file=sentinel.dump "$SOURCE"
```

With `directory`, also copy the directory `SENTINEL_SNAPSHOT_DIR`, after the dump. Take `pg_dump` from the server's
version of PostgreSQL or a later one. The addresses here start with `postgresql://`, without `+psycopg`.

To restore into an empty database:

```sh
pg_restore --no-owner --exit-on-error --dbname="$TARGET" sentinel.dump
uv run alembic upgrade head     # also gives the API's role its rights again
uv run sentinel verify          # reads every payload and compares its SHA-256
```

`sentinel verify` exits with 1 if a payload is missing or damaged, and names the records that depend on it. Keep
the worker stopped until it passes.

### Daily backups

With `SENTINEL_BACKUP_STORE`, the first `update` of each day (UTC) stores a backup of what cannot be collected
again ([ADR-023](../adr/023-backups.md)). `sentinel backup` makes one at once. The log line `backup stored` gives
the name and size, the table `backups` lists them with their SHA-256, and an alert appears if none succeeded for 48
hours.

The hosted site's backups are in the private Vercel Blob store `sentinel-backups`. Download one from the store's
page in the Vercel dashboard, and restore it as above. Then:

- In a database where SENTINEL has its own schema, as on Supabase, first set the user's search path:
  `ALTER ROLE sentinel_app SET search_path = sentinel;`
- Run `uv run sentinel verify`, then start the worker. The CVE List, NVD, EPSS and ATT&CK are empty until it has
  collected them again.
- Until the first `update` or `overview`, the overview is empty.

### Drill of 24 December 2026

A database with the full CVE List, NVD, KEV and a forecast was dumped in 9 seconds to 89 MB and restored to an
empty one in 26 seconds. All 24 tables had the same number of rows, among them 453,515 CVE records and 1,867
events. The payload, events and forecast had the same hashes on both sides. `sentinel verify` passed, and the
restored database still refused to delete an event.

## Limit the API to reading

The API opens read-only transactions only. With `SENTINEL_API_USES_READER_ROLE=true` it also takes on the role
`sentinel_reader` in each of them, which has no right but `SELECT`. Migrations create the role if their user may do
so, as in `compose.yaml`. Otherwise, an administrator of the database does it once:

```sql
CREATE ROLE sentinel_reader NOLOGIN;
GRANT sentinel_reader TO sentinel_app;  -- the user in SENTINEL_DATABASE_URL
```

The next `alembic upgrade head` gives the role its rights. Only then turn the setting on.

## Accounts

Administrators change roles with `PUT /api/v1/accounts/{id}/role` and see everybody at `GET /api/v1/accounts`. There
is no page for it yet. The table `audit_entries` lists changes and refusals.

To shut a person out at once, run `UPDATE accounts SET disabled_at = now() WHERE email = '...'` as the database's
owner. Their sessions stop working with it. If that was the last administrator, the person in
`SENTINEL_FIRST_ADMINISTRATOR` becomes one at their next sign-in.
