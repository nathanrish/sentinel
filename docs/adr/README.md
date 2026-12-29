# Architecture decisions

ADR-001 to ADR-010 come from section 17 of [the handover packet](../handover/01-handover-packet.md) and are
accepted. Later decisions are recorded here.

| ADR | Decision | Status |
| --- | --- | --- |
| [011](011-repository-layout.md) | One backend package with enforced modules | Accepted |
| [012](012-cve-list-primary.md) | CVE List as the main vulnerability source, NVD as a supplement | Accepted |
| [013](013-append-only-provenance.md) | Append-only raw records and events, with projections | Accepted |
| [014](014-open-source-stack.md) | Open-source dependencies only | Accepted |
| [015](015-first-forecast.md) | Weekly KEV additions as the first forecast | Assumed, awaiting the product owner |
| [016](016-m0-access.md) | Read-only API without accounts in M0 | Assumed, awaiting the product owner |
| [017](017-free-hosting.md) | Free hosting on Vercel and Supabase | Accepted. The database is replaced by 046 |
| [018](018-cve-list-storage.md) | CVE records as a projection, within a storage limit | Accepted |
| [019](019-epss-storage.md) | EPSS as current scores and a list of changes | Accepted |
| [020](020-attack-releases.md) | ATT&CK as states that hold for a range of releases | Accepted |
| [021](021-overview-projection.md) | The overview as one precomputed row | Accepted |
| [022](022-nvd-supplement.md) | NVD's own analysis as a supplement to the CVE List | Accepted |
| [023](023-backups.md) | Daily backups of what cannot be collected again | Accepted |
| [024](024-technique-claims.md) | Mappings from exploited CVEs to techniques, as claims | Accepted |
| [025](025-entity-resolution.md) | One vendor and product from many names, by rules and reviewed decisions | Accepted |
| [026](026-graph-in-postgresql.md) | The graph is read from PostgreSQL, one step at a time | Accepted |
| [027](027-actor-names.md) | Names of threat actors stay claims, and groups are never merged | Accepted |
| [028](028-accounts-and-writes.md) | Roles, sessions and guarded writes | Accepted |
| [029](029-link-reviews.md) | Analysts judge links beside the sources | Accepted |
| [030](030-sign-in-with-google.md) | Sign in with Google | Accepted |
| [031](031-certificates-of-malware-servers.md) | Certificates of malware servers, from abuse.ch | Accepted |
| [032](032-research-outside-the-application.md) | Models are trained outside the application | Accepted |
| [033](033-forecasts-for-new-cves.md) | Forecasts for new CVEs, stored by day and not shown yet | Accepted |
| [034](034-scenarios.md) | Scenarios state their assumptions and are kept in versions | Accepted |
| [035](035-effect-estimation.md) | Effects are estimated only where a causal graph identifies them | Accepted |
| [036](036-tabletop-exercises.md) | Tabletop exercises stay abstract | Accepted |
| [037](037-quantum-exposure.md) | Quantum exposure is judged from names, and unknown is never safe | Accepted |
| [038](038-crypto-inventories.md) | Cryptographic inventories need an authorisation, and their plan is a range | Accepted |
| [039](039-lab-sandbox.md) | Untrusted research code runs in a locked-down container | Accepted |
| [040](040-experiments.md) | Experiments are declared first, judged by an evaluator and kept for good | Accepted |
| [041](041-research-blog.md) | Blog articles are typed content that must cite | Accepted |
| [042](042-research-agents.md) | Research agents can only write programs, within a budget | Accepted |
| [043](043-model-registry.md) | A person promotes forecasting models, and rolls them back the same way | Accepted |
| [044](044-replay.md) | A replay reads the record as of a moment, and evidence can be checked by anyone | Accepted |
| [045](045-daily-reading-list.md) | Analysts see the order of new CVEs, not their probabilities | Accepted |
| [046](046-move-to-neon.md) | The hosted database moves to Neon, with one command | Accepted |
| [047](047-shared-cache.md) | Public answers may be kept by the CDN for minutes | Accepted |
