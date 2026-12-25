# ADR-023: Daily backups of what cannot be collected again

**Status:** Accepted, 25 December 2026

## Context
Supabase's free plan has no automatic backups. Losing the database would lose for good when SENTINEL first saw each
KEV change, the original payloads, and the issued forecasts with their outcomes. That record is what later shows
how good the forecasts were.

The rest is most of the database: the CVE List, NVD, EPSS and ATT&CK, about 360 of 380 MB. It can be collected
again. Copying it every day would use more than the 5 GB that the free plan lets out in a month.

## Decision
- The scheduled job makes **one backup a day**, before the long collections. It holds the whole schema, and the rows
  of every table except those that the models mark as `REBUILT`. A new table is therefore in the backup unless
  someone decides otherwise.
- The format is **`pg_dump`'s own**, so that `pg_restore` alone can restore it, without SENTINEL.
- Each backup is **read back**, compared by SHA-256 and read through by `pg_restore`. Only then does it count.
- The **newest 90** are kept. Old ones are deleted only after a new one succeeded, never by age alone.
- `SENTINEL_BACKUP_STORE` selects the place. The product owner chose a private **Vercel Blob** store for the hosted
  site. A directory is the other option, and `none` is the default.
- A backup older than 48 hours raises an alert.

## Consequences
- A backup of the full trial database takes 1.5 seconds and 0.9 MB, so 90 of them use about a tenth of the free 1 GB.
- At most a day of first sightings is lost. After a restore, the collectors load the rest, which takes about two days
  on the free host because of NVD's limits.
- EPSS history older than `SENTINEL_EPSS_BACKFILL_DAYS` comes back only if that setting covers it.
- The backups share a Vercel account with the site. Whoever loses or takes over that account has both.
- The image holds PostgreSQL's client tools, and the package depends on Vercel's Blob package.

## Alternatives
- A private GitHub repository would survive the loss of the Vercel account, but needs a second copy of the database
  password.
- A copy of the whole database exceeds the free transfer.
- Our own export format would avoid `pg_dump` in the image, but then only our own code could restore it.
