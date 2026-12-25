# ADR-027: Names of threat actors stay claims, and groups are never merged

**Status:** Accepted, 25 December 2026

## Context
Companies give the groups they track their own names, and disagree on which names mean the same group. ATT&CK lists
Andariel as a group of its own. MISP's list has it as a name of Lazarus Group, and also as a name of another entry,
Silent Chollima. Vendors can be merged because a company knows its own name (ADR-025). A threat actor does not
confirm anything.

The MISP galaxy is a list of 1,141 actors that a community maintains, free to use under CC0. Compared with the 180
current groups of ATT&CK 20.2, 168 share a name with it. 29 of those share names with more than one of its actors,
and 11 of its actors share names with more than one group.

## Decision
- **No group is merged with another,** whatever the sources say. MISP's entries are stored beside ATT&CK's groups.
- For each name of a group, the API lists **who uses it for whom**. If they disagree, all of them are listed, and no
  side is taken.
- Another source's entry that shares a name is shown as **an entry that shares a name**, with all ATT&CK groups to
  which that applies. It is not called the same group.
- Names are compared without case, spaces and punctuation. An entry that lists an ATT&CK ID refers to that group.
- An entry without a report is rejected and counted, as for every other claim.
- **MISP's countries and sponsors are not shown.** Naming a state is a stronger claim than a name, and M1 has no
  way yet to show how sure it is. They are kept in the raw records.
- The file is read at a **fixed commit**. The list changes often, and every edition is stored in a database that is
  limited to 500 MB. A newer commit is a reviewed change to one setting.

## Consequences
- The names are as old as the commit, until somebody changes it.
- It takes about 2.5 MB, most of it the source's own records.

## Alternatives
- One table of aliases that picks a winner. It would hide the disagreement that an analyst needs to see.
- Microsoft's or CrowdStrike's own name lists. They speak for one company each. They can be added as further
  sources in the same form.
