# ADR-017: Free hosting on Vercel and Supabase

**Status:** Accepted, 24 December 2026. The database moved to Neon on 28 December 2026
([ADR-046](046-move-to-neon.md)), so what this says about Supabase is history.

## Context
The product owner asked for Vercel, or another free option where Vercel has constraints. Vercel runs request
handlers and scheduled commands, not permanent processes. On its free Hobby plan:

| SENTINEL needs | Constraint | Answer |
| --- | --- | --- |
| A worker that never stops | None can run | A Vercel Schedule runs `sentinel update` every six hours |
| PostgreSQL | Vercel has none of its own | Supabase free plan: 500 MB, session pooler |
| A disk for snapshots | Files do not outlive a run | A second snapshot store in PostgreSQL |
| No public access before accounts exist (ADR-016) | Sites are public by default | Vercel Authentication on all deployments |

## Decision
One Vercel project, described by `vercel.json`, holds the web app, the API and the schedule. The schedule runs
the same container image as Docker Compose, without an HTTP address, so collection still cannot be started from
outside. Migrations run while the API is built, and then the overview is rebuilt
([ADR-021](021-overview-projection.md)). Only `main` deploys, because there is one database.

SENTINEL owns the `sentinel` schema and role in Supabase. Supabase's own HTTP API does not serve that schema.

## Consequences
- The Hobby plan is for personal, non-commercial use. Commercial use needs another plan or host.
- Schedules and container images are beta features of Vercel. A run may start up to 15 minutes late.
- Supabase pauses a free project after a week without activity. The collections keep it active.
- A migration reaches the database before the new code does, so each one must also suit the previous version.
- A push to `main` deploys without waiting for CI, so merge only what has passed.
- The session pooler allows 15 connections, and Vercel keeps idle copies of the API alive. So the hosted app opens a
  connection for each request and closes it afterwards, which makes requests a little slower.
- The connection to the database is encrypted, but the server's certificate is not checked.
- Only the optional backup store depends on Vercel ([ADR-023](023-backups.md)), nothing depends on Supabase, and
  Docker Compose works as before.

## Alternatives
- Vercel's older cron jobs run once a day on Hobby and need a public address.
- GitHub Actions could run the job, but adds a second place that holds the database password.
- Always-on free containers would need another account and often sleep when idle.
