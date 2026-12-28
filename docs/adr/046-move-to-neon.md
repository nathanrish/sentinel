# ADR-046: The hosted database moves to Neon, with one command

**Status:** Accepted for the preparation, 28 December 2026. The live site moves only after the product owner agrees.
Then this replaces the Supabase part of [ADR-017](017-free-hosting.md).

## Context
Supabase's free 500 MB are full around the end of February 2027 at today's growth of about 15 MB a month. Neon's free
plan has 1 GB per project. A test with all sources collected again took 434 MB there, and searches of all CVEs were
two to nine times faster. The forecasts, accounts, notes and the history of KEV cannot be collected again, so they
have to be moved.

The password of the live database is readable only by the deployed application. Nobody can run `pg_dump` against it
from outside without setting a new one.

## Decision
- **The deployment moves the data.** `sentinel move-database` runs in every build, between the migrations and the
  overview. It does nothing unless `SENTINEL_NEW_DATABASE_URL` is set, and nothing again once the copy is complete.
- **While that setting exists, it is the database in use**, for the site, the worker and the migrations.
- **All or nothing.** The copy reads one moment of the old database and writes in one transaction. It compares the
  number of rows and a hash of every table before it commits. If anything fails, the new database stays empty, the build
  fails, and the live site goes on with the old one.
- **The tables come from the database itself**, not from a list, so none can be forgotten.
- The old database is only read. It stays as it is until the product owner deletes it.
- The new database runs PostgreSQL 17, because the image that makes the backups has the tools of that version.

## Consequences
- What someone writes in the old database during the copy, which takes a few minutes, does not arrive. So
  the move happens between two collections, while nobody works on the site.
- Going back means losing what was written since the move.
- Neon's free plan stops the database until the next month after 5 GB of outgoing traffic. Collections need
  about 2 GB of it.
- Neon sleeps after five idle minutes. The first page after that takes about a second longer.
- SENTINEL avoids Neon's connection pooler, because pooled connections break the lock between collections.

## Alternatives
- `pg_dump` and `pg_restore` in the build. The API's build has no PostgreSQL tools, and the comparison would
  still be needed.
- Restoring the daily backup. It leaves out what can be collected again, which takes about 40 minutes to come back.
- Logical replication, without a pause. It needs rights on Supabase and work that a few quiet minutes do not justify.
- Keeping less detail on older CVEs. That wins about three months.
