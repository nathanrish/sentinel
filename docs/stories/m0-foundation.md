# M0 stories: foundation and data

Gate: all seven slices done, with at least four live forecasts scored.

## Slice 0: foundation

### S0-01 Reproducible project setup
**Status:** Done

As a contributor, I want one documented setup, so that a fresh clone runs the same everywhere.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S0-01.1 | ci | Given a fresh checkout, when dependencies install from the lockfiles, then installation succeeds without changing a lockfile |
| S0-01.2 | unit | Given a missing or malformed required setting, when configuration loads, then it fails and names the setting |
| S0-01.3 | unit | Given a database URL with a password, when settings are printed or logged, then the password is hidden |

### S0-02 Enforced module boundaries
**Status:** Done

As a maintainer, I want module dependencies checked by a tool, so that the modular monolith stays modular.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S0-02.1 | ci | Given a domain module that imports SQLAlchemy, FastAPI or httpx, when the architecture check runs, then it fails |
| S0-02.2 | ci | Given a business module that imports the API or worker layer, when the architecture check runs, then it fails |

### S0-03 Provenance and event schema
**Status:** Done

As an analyst, I want every fact stored with its origin, so that I can trace any claim.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S0-03.1 | integration | Given an empty database, when migrations run up, down and up again, then each run succeeds |
| S0-03.2 | integration | Given the migrated database, when it is compared with the models, then there is no difference |
| S0-03.3 | integration | Given a stored raw record, when the same source, record ID and content hash is inserted, then the database rejects it |
| S0-03.4 | integration | Given an event, when it is saved without a classification or with an unknown one, then the database rejects it |
| S0-03.5 | integration | Given evidence, when it points to a raw record that does not exist, then the database rejects it |
| S0-03.6 | integration | Given a stored raw record or event, when it is updated or deleted, then the database rejects the change |

### S0-04 API shell and health
**Status:** Done

As an operator, I want health endpoints, so that I can tell a dead process from a lost database.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S0-04.1 | integration | Given a running API, when `/api/v1/health` is called, then it returns 200 without using the database |
| S0-04.2 | integration | Given a reachable, migrated database, when `/api/v1/ready` is called, then it returns 200 |
| S0-04.3 | integration | Given an unreachable database, when `/api/v1/ready` is called, then it returns 503 and reveals no connection details |
| S0-04.4 | integration | Given an unknown resource or invalid parameter, when it is requested, then the error is a problem-details document with a request ID |
| S0-04.5 | integration | Given any response, when headers are read, then the security headers are present |
| S0-04.6 | integration | Given the published API description, when a stranger tries each operation that is not a GET, then every one returns 401 |

### S0-05 Web application shell
**Status:** Done

As a user, I want a navigable browser app, so that later features have a consistent home.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S0-05.1 | ui | Given the app, when it opens, then navigation lists only features that work |
| S0-05.2 | ui | Given an unknown address, when it opens, then a not-found page links back |
| S0-05.3 | ui | Given a failed API call, when a page renders, then it shows an error and a retry control |

### S0-06 Continuous integration
**Status:** Done

As a maintainer, I want every change checked, so that main always works.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S0-06.1 | ci | Given a pull request, when CI runs, then formatting, lint, types, boundaries, tests and builds all have to pass |
| S0-06.2 | ci | Given a dependency whose licence is not open source, when CI runs, then it fails |
| S0-06.3 | ci | Given a change to the API, when the generated client types are stale, then CI fails |
| S0-06.4 | unit | Given a story marked Done with an untested case, when the traceability check runs, then it fails and names the case |

### S0-07 Container deployment
**Status:** Done

As an operator, I want one command to run the whole system, so that it can be deployed to any container host.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S0-07.1 | ci | Given a clean machine, when `docker compose up` runs, then the web app, API, worker and database become healthy |
| S0-07.2 | ci | Given the images, when they run, then no process runs as root |
| S0-07.3 | manual | Given a push to `main`, when Vercel builds it, then the deployed app updates. The build does not wait for CI |

### S0-08 Free hosted deployment
**Status:** Done

As an operator without a server, I want the whole system on free hosting, so that it runs without my computer.
See [ADR-017](../adr/017-free-hosting.md).

| Case | Level | Given, when, then |
| --- | --- | --- |
| S0-08.1 | integration | Given the database snapshot store, when a payload is stored twice and read back, then the bytes match and one copy exists |
| S0-08.2 | integration | Given a damaged, missing or malformed snapshot key, when it is read from the database, then an error is raised |
| S0-08.3 | integration | Given a stored snapshot, when anything tries to change or delete it, then the database refuses |
| S0-08.4 | integration | Given `sentinel update`, when it runs, then it collects once, updates the forecast even after a failure, and its exit code shows the result |
| S0-08.7 | integration | Given `SENTINEL_KEEP_CONNECTIONS=false`, when the API has answered, then it holds no database connection |
| S0-08.5 | manual | Given the hosted site, when someone who is not signed in opens any page or API address, then they get no data |
| S0-08.6 | manual | Given the hosted site, when the schedule fires, then a new successful run shows on the sources page |

## Slice 1: KEV end to end

### S1-01 Source adapter contract
**Status:** Done

As a developer, I want one interface for every source, so that adding a provider does not change the pipeline.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S1-01.1 | unit | Given a timeout, connection error, 429 or 5xx, when a fetch runs, then it retries with growing delays up to a limit |
| S1-01.2 | unit | Given a 429 with `Retry-After`, when a fetch retries, then it waits at least that long, up to a cap |
| S1-01.3 | unit | Given a 4xx other than 429, when a fetch runs, then it fails at once |
| S1-01.4 | unit | Given a response larger than the limit, when it is read, then the fetch stops with an error |

### S1-02 KEV parsing and validation
**Status:** Done

As an analyst, I want bad source data rejected, so that a broken feed never corrupts what I see.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S1-02.1 | contract | Given a recorded real catalogue, when it is parsed, then every entry is read with the right types |
| S1-02.2 | contract | Given text that is not JSON, or lacks the catalogue fields, when it is parsed, then the run fails as malformed |
| S1-02.3 | contract | Given a declared count that differs from the entries, when it is parsed, then the run fails as partial |
| S1-02.4 | contract | Given one invalid entry among valid ones, when it is parsed, then valid entries continue and the invalid one is reported |
| S1-02.5 | contract | Given an unknown extra field, when it is parsed, then parsing succeeds and the field stays in the raw record |
| S1-02.6 | unit | Given an absent ransomware or CWE value, when it is parsed, then it is unknown, not "no" or zero |

### S1-03 Idempotent KEV ingestion
**Status:** Done

As an operator, I want collectors to be safe to repeat, so that retries never create duplicates.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S1-03.1 | integration | Given an empty database, when the catalogue is collected, then each entry has one raw record, one listed event and evidence |
| S1-03.2 | integration | Given a collected catalogue, when the same one is collected again, then only a new run is recorded |
| S1-03.3 | integration | Given a changed entry, when it is collected, then a new raw record and an amended event appear and the old record stays |
| S1-03.4 | integration | Given an entry that disappears, when the catalogue is collected, then it is marked removed with an event, not deleted |
| S1-03.5 | integration | Given a catalogue that lost over 10% of its entries, when it is collected, then the run fails and nothing is marked removed |
| S1-03.6 | integration | Given a failure part way through, when the run ends, then no partial data is saved and the run is recorded as failed |
| S1-03.7 | integration | Given a collection in progress, when a second one starts, then the second is skipped |
| S1-03.8 | integration | Given a removed entry that returns, when it is collected, then it is listed again with a new event |
| S1-03.9 | integration | Given a catalogue older than the last one collected, when it is collected, then the run fails and nothing changes |

### S1-04 Raw snapshots
**Status:** Done

As a researcher, I want each payload kept exactly as received, so that results can be reproduced.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S1-04.1 | unit | Given a payload, when it is stored and read back, then the bytes match and its key is its SHA-256 |
| S1-04.2 | unit | Given an identical payload, when it is stored again, then one compressed copy exists |
| S1-04.3 | unit | Given a damaged snapshot, when it is read, then an integrity error is raised |
| S1-04.4 | unit | Given a key that is not a SHA-256 digest, when it is read, then it is refused |

### S1-05 Vulnerability API
**Status:** Done

As a user, I want to search and open KEV entries, so that I can find what matters.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S1-05.1 | integration | Given collected entries, when the list is requested, then it is newest first with a total and page size limit |
| S1-05.2 | integration | Given a search text, when it matches a CVE ID, vendor, product or name in any letter case, then those entries return |
| S1-05.3 | integration | Given a search containing `%` or `_`, when it runs, then those characters match literally |
| S1-05.4 | integration | Given ransomware and date filters, when they are combined, then only entries matching all of them return |
| S1-05.5 | integration | Given a CVE, when its detail is requested, then listing data and current status return, and an unknown CVE gives 404 |
| S1-05.6 | integration | Given a CVE, when its evidence is requested, then every event shows source, link, retrieval time and content hash |
| S1-05.7 | integration | Given a removed entry, when the list is requested, then it is left out unless asked for, and its detail says removed |

### S1-06 Source freshness
**Status:** Done

As a user, I want to see how current each source is, so that I do not trust stale data.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S1-06.1 | unit | Given the time of the last success, when freshness is worked out, then it is fresh, stale or never collected |
| S1-06.2 | integration | Given a failed run after a good one, when sources are requested, then both the last success and the failure show |
| S1-06.3 | integration | Given several runs, when they are requested, then newest come first with counts and a safe error summary |

### S1-07 KEV screens
**Status:** Done

As a user, I want list, detail and source pages, so that I can use the data in a browser.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S1-07.1 | ui | Given entries, when the list opens, then rows show CVE, name, vendor, product, date added and ransomware status |
| S1-07.2 | ui | Given a search or filter, when it changes, then the address changes too and reopening it restores the view |
| S1-07.3 | ui | Given no matches, when the list renders, then an empty state offers to clear the filters |
| S1-07.4 | ui | Given source text containing HTML, when it renders, then it appears as plain text |
| S1-07.5 | ui | Given an unknown value, when it renders, then it reads "Unknown" |
| S1-07.6 | ui | Given evidence, when the detail page opens, then each item shows its source link, retrieval time and hash |
| S1-07.7 | ui | Given a stale or failed source, when any data page opens, then a notice says so |
| S1-07.8 | e2e | Given a collected catalogue, when a user searches, opens a CVE and follows its evidence, then each step works |

### S1-08 Scheduled collection
**Status:** Done

As an operator, I want collection to run by itself, so that data stays current.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S1-08.1 | unit | Given the worker, when it starts, then each enabled source is scheduled at its interval and runs once at once |
| S1-08.2 | unit | Given a collector that raises an error, when it runs, then the worker logs it and continues |
| S1-08.3 | integration | Given the command line, when a source is collected by hand, then the exit code shows success or failure |

## Slice 2: forecast and ledger

### S2-01 Weekly KEV dataset
**Status:** Done

As a researcher, I want weekly counts built only from what was known at the time, so that tests are honest.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S2-01.1 | unit | Given listing dates, when they are grouped, then weeks run Monday to Sunday in UTC and empty weeks count as zero |
| S2-01.2 | integration | Given records retrieved after the cutoff, when the dataset is built, then they are excluded |
| S2-01.3 | unit | Given a week still in progress, when the dataset is built, then it is left out |
| S2-01.4 | integration | Given the same snapshot and cutoff, when the dataset is built twice, then its hash is identical |

### S2-02 Baseline model
**Status:** Done

As a researcher, I want a simple calibrated baseline, so that later models have a bar to beat.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S2-02.1 | unit | Given overdispersed counts, when the model is fitted, then its probabilities sum to 1 and its mean matches the window |
| S2-02.2 | unit | Given counts with no overdispersion, when it is fitted, then it falls back to Poisson |
| S2-02.3 | unit | Given all-zero or too little history, when it is fitted, then the result is valid or the forecast is refused, never infinite |
| S2-02.4 | unit | Given a distribution, when an 80% interval is requested, then it holds at least 80% of the probability |

### S2-03 Rolling backtest
**Status:** Done

As a researcher, I want a reproducible backtest, so that anyone can check the numbers.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S2-03.1 | unit | Given a series, when future values are changed, then no earlier forecast changes |
| S2-03.2 | contract | Given the pinned snapshot, when the backtest runs, then log score, mean error and coverage equal the recorded results |
| S2-03.3 | unit | Given two models, when they are compared, then the report includes a 95% interval on the score difference |

### S2-04 Immutable prediction ledger
**Status:** Done

As an analyst, I want issued forecasts locked, so that the track record cannot be rewritten.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S2-04.1 | integration | Given an issued forecast, when it is updated or deleted, then the database rejects it |
| S2-04.2 | integration | Given a target week that has started, when a forecast is issued for it, then it is refused |
| S2-04.3 | integration | Given a forecast for a week and model version, when it is issued again, then no second one is created |
| S2-04.4 | integration | Given stale source data, when a forecast is due, then it is not issued and the reason is recorded |
| S2-04.5 | integration | Given an error found later, when it is corrected, then a linked correction is added and the original stays |

### S2-05 Outcome scoring and forecast screen
**Status:** Done

As an analyst, I want forecasts scored in public view, so that I know how far to trust them.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S2-05.1 | integration | Given a finished week and a later successful collection, when scoring runs, then count, scores and evidence snapshot are stored once |
| S2-05.2 | integration | Given a finished week without a later collection, when scoring runs, then the outcome stays pending |
| S2-05.3 | ui | Given a forecast, when it shows, then interval, target, cutoff, model version and "listing activity, not attacks" are visible |
| S2-05.4 | ui | Given fewer than 10 scored forecasts, when the track record shows, then it warns that the sample is small |

## Slice 3: CVE records

### S3-01 CVE List collection
**Status:** Done

As an analyst, I want the full CVE List, so that coverage does not depend on NVD.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S3-01.1 | contract | Given recorded published, rejected and minimal records, when parsed, then each maps correctly |
| S3-01.2 | integration | Given an interrupted first load, when it resumes, then it continues without duplicates |
| S3-01.3 | integration | Given a day of changes, when an incremental run completes, then only changed records are processed |
| S3-01.4 | contract | Given CISA's added container, when parsed, then its values are credited to CISA and not to the CVE's issuer |
| S3-01.5 | unit | Given a connection lost during a large download, when it continues, then no byte is missing or repeated |
| S3-01.6 | integration | Given a day of changes, when an incremental run completes, then the database sends no more rows than there are changes |

### S3-02 NVD supplement
**Status:** Done

As an analyst, I want NVD data where it exists, so that I gain its analysis without relying on it.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S3-02.1 | unit | Given a request budget, when many pages are fetched, then the confirmed limit is never exceeded |
| S3-02.2 | integration | Given a long gap since the last sync, when it runs, then the period is split into allowed ranges with no gaps |
| S3-02.3 | contract | Given a record NVD has not enriched, when parsed, then its status is kept and no score is made up |
| S3-02.4 | integration | Given NVD is unavailable, when a user searches, then CVE List data still works and NVD shows as stale |
| S3-02.5 | integration | Given a CVE that only NVD scored, when the list is filtered by severity, then it is found and NVD is named |
| S3-02.6 | integration | Given a first load that is cut off, when the next run starts, then it goes on from the last saved page |
| S3-02.7 | ui | Given what NVD says about a CVE, when its page opens, then NVD's status, scores and weaknesses stand apart from the CVE record |
| S3-02.8 | ui | Given any page, when shown, then it carries the notice that NVD's terms require |

### S3-03 Scores by provider
**Status:** Done

As an analyst, I want each score with its provider, so that disagreement stays visible.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S3-03.1 | integration | Given two providers with different CVSS scores, when saved, then both remain with provider and version |
| S3-03.2 | integration | Given no score, when the CVE is read, then the value is null and the reason is given |
| S3-03.3 | ui | Given several scores, when the page renders, then the provider of the highlighted score is named |

### S3-04 Search across all CVEs
**Status:** Done

As a user, I want fast search and filters, so that I can work across the whole list.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S3-04.1 | integration | Given the full list, when searched by ID, product or text, then CVEs outside KEV are found |
| S3-04.2 | integration | Given filters for severity, date, KEV and CWE, when combined, then all apply |
| S3-04.3 | integration | Given 300,000 records, when a filtered first page is requested, then the 95th percentile is under 500 ms |
| S3-04.4 | integration | Given 300,000 records, when a word of only a few old ones is searched, then each answer comes in under 500 ms |
| S3-04.5 | integration | Given a search, when its pages are read, also past the last one, then order and total stay the same |

### S3-05 Affected products
**Status:** Done

As an analyst, I want affected versions as the source states them, so that I do not misread exposure.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S3-05.1 | contract | Given version ranges and default status, when parsed, then affected, unaffected and unknown stay distinct |
| S3-05.2 | ui | Given products from two providers, when shown, then each list names its provider |

### S3-06 The CVE List within a storage limit
**Status:** Done

As an operator, I want the CVE List to fit a small free database, so that hosting costs nothing.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S3-06.1 | integration | Given a detail window, when an older CVE is stored, then its ID, name, products and scores stay searchable and its text is left out |
| S3-06.2 | integration | Given a detail window, when a CVE is in KEV, then its full detail is kept whatever its age |
| S3-06.3 | integration | Given a stored CVE that grows older than the window, when collection runs, then its text is removed |
| S3-06.4 | integration | Given a database at its size limit, when CVE collection runs, then it stops with a clear reason and KEV collection still works |
| S3-06.5 | ui | Given a CVE without its text, when it is shown, then the page says so and links to the official record |

## Slice 4: EPSS

### S4-01 Daily EPSS collection
**Status:** Done

As an analyst, I want daily EPSS scores, so that I can see estimated exploitation probability.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S4-01.1 | contract | Given a recorded daily file, when parsed, then score date and model version come from its header |
| S4-01.2 | integration | Given a daily file, when collected twice, then scores are not duplicated |
| S4-01.3 | integration | Given a missed day, when collection resumes, then the gap is filled from the archive |
| S4-01.4 | contract | Given a score outside 0 to 1, when parsed, then the row is rejected and reported |
| S4-01.5 | integration | Given a day that was never published, when collection fills a gap, then the other days are still saved |
| S4-01.6 | integration | Given a detail window, when scores are saved, then every CVE has its current score and only recent and KEV entries have history |
| S4-01.7 | integration | Given no new day, when a run completes, then it does not read the stored scores |

### S4-02 EPSS history
**Status:** Done

As an analyst, I want score history with model changes marked, so that I do not mistake them for risk changes.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S4-02.1 | integration | Given history across a model change, when requested, then each point has its model version |
| S4-02.2 | ui | Given such history, when charted, then the change is marked and the line is broken there |
| S4-02.3 | ui | Given a CVE without a score, when shown, then it reads "Not scored" and not 0% |

### S4-03 Separate signals
**Status:** Done

As an analyst, I want CVSS, EPSS and KEV kept apart, so that severity, likelihood and evidence are not confused.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S4-03.1 | ui | Given all three, when the page renders, then each has its own label, provider and date |
| S4-03.2 | integration | Given the API, when a CVE is read, then no blended risk score exists |

## Slice 5: ATT&CK

### S5-01 Versioned ATT&CK catalogue
**Status:** Done

As an analyst, I want techniques, groups and software by version, so that references stay stable.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S5-01.1 | contract | Given a pinned release, when loaded, then object counts match and revoked objects are marked |
| S5-01.2 | integration | Given a newer release, when loaded, then the older version stays readable |
| S5-01.3 | ui | Given any ATT&CK page, when shown, then the version and MITRE's copyright notice are visible |

### S5-02 Sourced relationships
**Status:** Done

As an analyst, I want relationships with their origin, so that inference never looks like fact.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S5-02.1 | integration | Given a relationship, when saved without evidence or type, then it is rejected |
| S5-02.2 | integration | Given a CVE and a technique with no source linking them, when either is read, then no link is shown |

## Slice 6: hardening

### S6-01 Failure handling
**Status:** Done

As an operator, I want outages contained, so that users see stale data and not errors.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S6-01.1 | e2e | Given every source is down, when users browse, then pages work with stale notices |
| S6-01.2 | integration | Given a missed scheduled run, when the threshold passes, then an alert condition is exposed |

### S6-02 Backup and restore
**Status:** Done

As an operator, I want a proven restore, so that data loss is recoverable.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S6-02.1 | manual | Given a backup, when restored to an empty system, then row counts and snapshot hashes match |
| S6-02.2 | integration | Given a restored database, when integrity is checked, then every raw record's snapshot exists and verifies |

Evidence for S6-02.1: the [drill of 24 December 2026](../operations/runbook.md#drill-of-24-december-2026).

### S6-03 Security review
**Status:** Done

As a maintainer, I want security checked before release, so that a public project is safe to run.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S6-03.1 | ci | Given a known vulnerable dependency or committed secret, when CI runs, then it fails |
| S6-03.2 | integration | Given the API's database role, when it tries to write, then it is refused |
| S6-03.3 | manual | Given the threat model, when it is reviewed, then every high risk has a control or an accepted reason |

Evidence for S6-03.3: the [threat model](../security/threat-model.md).

### S6-04 Observability
**Status:** Done

As an operator, I want metrics and structured logs, so that I can find a fault quickly.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S6-04.1 | integration | Given a request or collector run, when it ends, then duration and result are measured |
| S6-04.2 | unit | Given any log line, when written, then it is JSON with a request or run ID and no secret |

### S6-05 Accessibility and use
**Status:** Done

As a user, I want to work by keyboard and screen reader, so that the app is usable by everyone.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S6-05.1 | e2e | Given each page, when an automated WCAG 2.1 AA check runs, then there are no violations |
| S6-05.2 | e2e | Given only a keyboard, when a user searches and opens evidence, then every step is possible with visible focus |

### S6-06 Daily backup
**Status:** Done

As an operator, I want a daily copy kept outside the database, so that losing the database does not lose the record
of forecasts and first sightings.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S6-06.1 | integration | Given several runs in a day, when they end, then there is one backup for that day, and only the newest 90 are kept |
| S6-06.2 | integration | Given a backup, when restored to an empty database, then everything that cannot be collected again matches, history stays append-only, and the next collection loads the rest |
| S6-06.3 | integration | Given a stored copy that differs from the original, when it is read back, then the backup fails and does not count |
| S6-06.4 | integration | Given no recent backup, when the threshold passes, then an alert is exposed |
| S6-06.5 | contract | Given Vercel's storage, when a backup is stored, then it is private, and can be read, listed and deleted |
| S6-06.6 | ci | Given the released image, when it makes a backup, then PostgreSQL's own tool restores it |
| S6-06.7 | integration | Given `SENTINEL_KEEP_CONNECTIONS=false`, as on the hosted site, when a backup is made, then it succeeds |

### S6-07 Move to another database server
**Status:** Done

As an operator, I want to move everything to another server in one step, so that the site gets more room and loses
nothing.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S6-07.1 | integration | Given a filled database, when it is moved, then every table matches, history stays append-only, and the next collection continues |
| S6-07.2 | integration | Given a move that fails or arrives different, when it ends, then the new database is still empty and a second try works |
| S6-07.3 | integration | Given a finished move, when the command runs again, as with every deployment, then it changes nothing |
| S6-07.4 | integration | Given a new database that holds other data, when the move starts, then it is refused |
| S6-07.5 | integration | Given no new database, when the command runs, then nothing happens |
| S6-07.6 | unit | Given an address as Neon shows it, when the settings are read, then the driver is named and the connection pooler is avoided |

## Slice 7: command center

### S7-01 Precomputed overview
**Status:** Done

As a user, I want the overview at once, so that totals over the whole CVE List do not make me wait.
See [ADR-021](../adr/021-overview-projection.md).

| Case | Level | Given, when, then |
| --- | --- | --- |
| S7-01.1 | integration | Given collected sources, when the overview is built, then it counts CVEs by severity and by week and score, with unscored ones apart |
| S7-01.2 | integration | Given KEV entries, when the overview is built, then each listed one has its dates, its CVSS score with provider and its EPSS score, and removed ones are left out |
| S7-01.3 | integration | Given a stored overview, when it is requested, then it is returned with the time it was built, and without one it is built for the request |
| S7-01.4 | integration | Given `sentinel update`, when a collection fails, then the overview is still refreshed |
| S7-01.5 | integration | Given EPSS changes in the last seven days, when the overview is built, then the largest rises are listed, unless the model changed in between |
| S7-01.6 | integration | Given a new version of the app, when `sentinel overview` runs, then the overview is stored without a collection |

### S7-02 Command center screen
**Status:** Done

As an analyst, I want one screen that shows what changed and what is exploited, so that I know where to look first.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S7-02.1 | ui | Given the app, when it opens, then the command center shows totals, exploited CVEs, the forecast and the state of each source |
| S7-02.2 | ui | Given a period, ransomware or vendor filter, when it changes, then every panel on exploited CVEs follows and the address keeps it |
| S7-02.3 | ui | Given any chart, when shown, then it states its population, period, unit and source, and offers the same data as a table |
| S7-02.4 | ui | Given a source without data, when its panel renders, then it says that nothing was collected and shows no zero |
| S7-02.5 | ui | Given a browser without 3D graphics, when the landscape renders, then the flat map shows the same data |
| S7-02.6 | e2e | Given collected data, when a user selects a vendor and opens one of its CVEs, then each step works |

### S7-03 ATT&CK matrix and relationship map
**Status:** Done

As an analyst, I want to see which techniques many groups use, so that I can choose where defence matters most.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S7-03.1 | integration | Given a release, when the matrix is requested, then each current technique has its tactics and the number of groups that a source says use it or its sub-techniques |
| S7-03.2 | ui | Given the matrix, when shown, then techniques stand under their tactics with their counts and open their page |
| S7-03.3 | ui | Given an ATT&CK object, when its map is drawn, then it holds the same relationships as the list and says when more exist |

### S7-04 Search from anywhere
**Status:** Done

As a user, I want one search box for everything, so that I can jump to a CVE, technique or group.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S7-04.1 | ui | Given a text, when it is searched, then matching CVEs, ATT&CK objects and pages are listed apart |
| S7-04.2 | ui | Given only a keyboard, when Ctrl+K, arrow keys and Enter are used, then the chosen result opens |

### S7-05 Visual CVE and forecast pages
**Status:** Done

As an analyst, I want signals and forecasts drawn, so that I can judge them at a glance.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S7-05.1 | ui | Given a CVE, when its page opens, then severity, likelihood and exploitation are three separate instruments, each with its provider |
| S7-05.2 | ui | Given a CVE with dates, when its page opens, then they stand on one timeline in order |
| S7-05.3 | integration | Given a forecast, when it is requested, then the probability of each count is included and matches the stored distribution |
| S7-05.4 | ui | Given a forecast, when it shows, then the distribution, its range and past weeks are drawn, with forecasts apart from observations |

### S7-06 Front page
**Status:** Done

As a visitor, I want to see what SENTINEL is and how it works, so that I know whether it is for me before I read data.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S7-06.1 | ui | Given the address of the site, when it opens, then the front page says what SENTINEL does and links to the command center |
| S7-06.2 | ui | Given collected data, when the front page shows a number, then it is the current one and its source is named |
| S7-06.3 | ui | Given no data or no 3D graphics, when the front page opens, then it explains SENTINEL without numbers or animation |
| S7-06.4 | ui | Given moving pictures, when the visitor pauses them, then they stop, and with reduced motion they never start |
| S7-06.5 | ui | Given an address of the command center from before, when it opens, then its filters still apply |
| S7-06.6 | e2e | Given a visitor, when they scroll to the end and follow the link, then the command center opens |
| S7-06.7 | ui | Given the front page, when a visitor looks for more to read, then it links to the blog |

### S7-07 Public answers from a shared cache
**Status:** Done

As a visitor, I want data that did not change to come at once, so that the free database is not asked for the same
answer again and again. See [ADR-047](../adr/047-shared-cache.md).

| Case | Level | Given, when, then |
| --- | --- | --- |
| S7-07.1 | integration | Given a public answer, when it is sent, then a shared cache may keep it for minutes and a browser asks again |
| S7-07.2 | integration | Given every route that looks at who asks, when it answers, then no cache may keep it, also for a signed-in administrator |
| S7-07.3 | integration | Given an error or the state of the server, when it is sent, then no cache may keep it |
| S7-07.4 | integration | Given verdicts of analysts on links, when a node of the graph is requested, then no cache may keep it, so a new verdict shows at once |

### S7-08 Each page's code when it is opened
**Status:** Done

As a visitor, I want the site to fetch only the page that I open, so that the first one comes sooner.

| Case | Level | Given, when, then |
| --- | --- | --- |
| S7-08.1 | e2e | Given the front page, when it opens, then no other page's code is fetched until that page is opened |
| S7-08.2 | ui | Given a tab from before a new version, when a page's code is gone, then the tab loads again, once within a minute |
| S7-08.3 | ui | Given code that can't be fetched, when a page opens, then the site says so, and other pages still open |
| S7-08.4 | e2e | Given a page whose code is on the way, when the page before it still had something to do, then the visitor gets the opened page |
