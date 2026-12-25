# ADR-024: Mappings from exploited CVEs to techniques, as claims

**Status:** Accepted, 25 December 2026

## Context
The graph needs a link between vulnerabilities and what attackers do. Neither the CVE List, NVD nor KEV names an
ATT&CK technique. Guessing one, for example from the weakness, would present an inference as a fact.

MITRE's Center for Threat-Informed Defense maps KEV entries to techniques by hand, under the Apache licence. Its
edition of 28 July 2025 has 1,183 mappings of 419 CVEs to 155 techniques, each with a type and nearly all with
reports. It was made for ATT&CK 16.1, and SENTINEL has 20.2, in which some of these techniques are revoked.

## Decision
- A mapping is stored as a **claim of its source**, with its comment, its reports and the ATT&CK version it was made
  for. It is never shown as observed.
- **Without a report there is no claim.** Such a mapping is rejected and counted. Addresses that the source ran
  together are separated.
- The technique is stored **as the source names it** and looked up in the ATT&CK release when it is read. If MITRE
  revoked it, its replacement is shown beside it. So neither source must be collected before the other.
- A claim **holds for a period**. When an edition drops or changes it, the old one ends and stays. The same
  statement for a later ATT&CK version is not a change.
- An edition that lacks more than half of the current claims is refused.
- Collection uses the same path as KEV: the file is kept as a snapshot and each mapping as a raw record.

## Consequences
- Most CVEs have no mapping: 419 of KEV's 1,867, and none outside it. That says nothing about the others, and the
  pages must say so.
- The source appears about twice a year, at a new address each time. The address is a setting with a default in the
  code, so a new edition needs a change by hand.
- The claims are in the daily backup, because the dates on which they were first seen cannot be collected again.

## Alternatives
- Weakness to attack pattern to technique, through MITRE's CWE and CAPEC. It covers more CVEs, but gives many
  techniques for each that no report supports.
- Finding the newest edition through GitHub's API. Its limit is shared by everyone who uses the same address, as
  hosted functions do.
