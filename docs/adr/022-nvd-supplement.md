# ADR-022: Collect NVD's own analysis as a supplement

**Status:** Accepted, 24 December 2026

## Context
[ADR-012](012-cve-list-primary.md) makes the CVE List the main source and NVD a supplement. Of the 453,515 CVEs in
the list, 195,679 have no score from anyone in it, because NVD used to score most CVEs itself. A severity filter
on the CVE List alone misses them without saying so.

NVD allows 5 requests in 30 seconds without a key, 2,000 records in each, and one automated update every two hours.
It refuses date ranges over 120 days. Reading everything once takes 227 requests, or 25 minutes. The hosted job
stops after 5 minutes ([ADR-017](017-free-hosting.md)).

## Decision
- **Only what NVD itself says is kept:** its status, CVSS scores, weaknesses and time of change. NVD's records also
  repeat the scores of others, which the CVE List already holds.
- The analysis is stored in **compressed blocks** of up to 1,000 CVEs, like EPSS ([ADR-019](019-epss-storage.md)).
- **The main score** of a CVE is its issuer's, then that of another provider in the CVE List, then NVD's. The
  provider is always named. Weaknesses that NVD names count in the filter too.
- **The first load saves its position with every page**, so that a run which is cut off costs one page. Changes made
  meanwhile are read afterwards by date range.
- A range with more than 20,000 changes is halved until a run can finish it. Its pages are read from last to
  first, because a record that changes again leaves the range and moves the others up.
- The list's index holds only the date of publication, which halves it and pays for part of NVD's space. The space
  of replaced rows is freed when 2% of the table is dead, and not 20%.
- Requests are 6.5 seconds apart, including repeated ones. NVD comes last in a run, so it delays nothing else.

## Consequences
- On the free host, the first load spreads over several runs, about two days. Until it is complete, the page of a
  CVE may have no NVD part, and the source counts as never collected.
- In a trial with the whole list, NVD filled in 169,210 of the missing scores. Its data and the changed rows took
  about 50 MB, and the smaller index saved 16 MB. With EPSS and ATT&CK, about 435 MB are expected in all.
  The list grows every year, so storage needs another decision before the limit of 500 MB is reached.
- SENTINEL needs no key. With one, the limit is ten times higher, but it would be one more secret to manage.
- NVD analyses only selected CVEs since April 2026. The status shows when it has not analysed one.
- NVD asks for this notice wherever its data is shown: "This product uses data from the NVD API but is not endorsed
  or certified by the NVD."

## Alternatives
- Storing every NVD record would repeat the CVE List and exceed the free storage.
- Looking CVEs up when a page is opened would tie the page to NVD's limits and leave the filter incomplete.
