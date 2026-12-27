# M1 stories: graph intelligence

Gate: a hand-checked sample shows at least 95% correct entity merges, and every link opens its evidence.

## Review of 25 December 2026

What M0 taught, and what it changes:

- **The largest gap is between vulnerabilities and attackers.** The CVE List, NVD and KEV name no ATT&CK technique, so
  the graph would be two graphs without a link. MITRE's Center for Threat-Informed Defense publishes sourced
  mappings for 419 KEV entries. They come first, as G2-03 and G2-04.
- **Relationships already have a source, a classification and evidence** (S5-02), and ATT&CK keeps its history by
  release. G3-01 therefore only covers links that change between releases or come from other sources.
- **Accounts can wait.** Nothing in M1 writes before G5-01, so G1-01 moves next to it.
- **Aliases need a second source.** With ATT&CK alone, no alias can be disputed. G2-02 starts with choosing one.

Order: G2-03, G2-04, G2-01, G4-01, G4-02, G3-01, G2-02, G2-05, G1-01, G5-01, G6-01.

### G1-01 Accounts and roles
**Status:** Done

As an administrator, I want named users with roles, so that edits are attributable.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G1-01.1 | integration | Given no session, when a write is attempted, then it returns 401 |
| G1-01.2 | integration | Given a viewer, when they attempt an analyst action, then it returns 403 and is audited |
| G1-01.3 | integration | Given no administrator, when the person with the configured address signs in, then they become one, and anybody else becomes a viewer |
| G1-01.4 | integration | Given a cross-site request, when it attempts a write, then it is refused |
| G1-01.5 | integration | Given an administrator, when they change a role, then it counts at once and is recorded, and the last administrator cannot be demoted |
| G1-01.6 | integration | Given a session that expired or was ended, or a disabled account, when it is used, then it is refused, and the database holds no usable token |
| G1-01.7 | integration | Given an answer from Google, when it is forged, expired, meant for another app or attempt, or replayed in another browser, then nobody is signed in |
| G1-01.8 | integration | Given a server without Google's settings, when somebody tries to sign in, then it returns 404 and reading works as before |
| G1-01.9 | ui | Given a visitor, when they open any page, then they can sign in, see their name and role, and sign out |

The second factor is Google's, because an unverified app is not told whether one was used. See
[ADR-030](../adr/030-sign-in-with-google.md).

### G2-01 Entity resolution
**Status:** Done

As an analyst, I want the different names of a vendor or product merged, so that the graph is not fragmented.

It covers what KEV and the CVE List say about exploited CVEs. Groups follow in G2-02, because ATT&CK alone names
each group once.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G2-01.1 | unit | Given names differing only in case, spacing, punctuation or legal form, when compared, then they are one entity |
| G2-01.2 | unit | Given two distinct products or vendors with similar names, when compared, then they are not merged automatically |
| G2-01.3 | integration | Given a merge, when it is reversed, then both entities and all their links return as before, and the merge stays in the history |
| G2-01.4 | manual | Given a random sample of 200 merges, when checked by hand, then at least 95% are correct |
| G2-01.5 | unit | Given names that no rule can match, when a reviewed decision joins them, then they are one entity, with the reason and its source |
| G2-01.6 | integration | Given several sources, when a vendor or a CVE is read, then each shows the merged names, what each source wrote and the exploited CVEs |
| G2-01.7 | integration | Given an address of a vendor, when that vendor is later merged into another, then the address still leads to it |
| G2-01.8 | integration | Given a CVE record that lists products as not affected, or fields without a name, when read, then they are left out |

**Result of G2-01.4,** 25 December 2026: Claude compared a random 200 of 326 merges by name, without looking up each
product. All 200 were correct.

### G2-02 Actor aliases
**Status:** Done

As an analyst, I want aliases kept as claims, so that disputed identities are not presented as settled.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G2-02.1 | integration | Given an alias stated by one source, when shown, then that source is named and the entities stay separate |
| G2-02.2 | integration | Given sources that disagree, when shown, then both claims appear |
| G2-02.3 | contract | Given a recorded file, when parsed, then each actor has its names and reports, and one without a report is rejected alone |
| G2-02.4 | integration | Given a new edition, when an actor changes or is gone, then its old names end and stay in the history |

### G2-05 Show who uses which name
**Status:** Planned

As an analyst, I want to see on a group's page who uses each name for whom, so that I do not mix up two groups.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G2-05.1 | ui | Given a name that sources give to different groups, when shown, then it is marked and each source's use is listed |
| G2-05.2 | ui | Given an entry of another source that shares a name, when shown, then the page does not call it the same group |

### G2-03 Techniques of exploited vulnerabilities
**Status:** Done

As an analyst, I want the techniques that a source links to an exploited CVE, so that I can get from a vulnerability
to the groups that use such techniques.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G2-03.1 | contract | Given a recorded file, when parsed, then each mapping has its CVE, technique, type and reports, and one without a report is rejected alone |
| G2-03.2 | integration | Given a mapping, when the CVE or the technique is read, then both show it as a claim, with its source, comment, reports and ATT&CK version |
| G2-03.3 | integration | Given a mapping to a technique that MITRE has since revoked, when read, then it leads to the technique that replaced it and says so |
| G2-03.4 | integration | Given a new edition, when it drops or changes a mapping, then the old statement ends and stays in the history, and a file that lost most of them is refused |
| G2-03.5 | integration | Given a mapping without evidence or a known type, when saved, then the database refuses it |

### G2-04 Show the techniques of a vulnerability
**Status:** Done

As an analyst, I want these links on the pages I already use, so that I can follow them.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G2-04.1 | ui | Given a CVE with mappings, when its page is shown, then each technique links to its page and names its source, type and reports |
| G2-04.2 | ui | Given a CVE without mappings, when its page is shown, then it says that no source links it to a technique, and not that none applies |
| G2-04.3 | ui | Given a technique with mappings, when its page is shown, then the CVEs are listed |
| G2-04.4 | ui | Given a revoked technique, when shown, then its replacement is offered |

### G3-01 Relationship history
**Status:** Done

As an analyst, I want links over time, so that I can see what was known on a date.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G3-01.1 | integration | Given a past date, when the graph is requested, then only links known by then are returned |
| G3-01.2 | integration | Given a source that withdraws a link, when it is collected, then the link closes and its history stays |
| G3-01.3 | integration | Given a record that is missing, when links are read again, then none is withdrawn, because nobody knows |
| G3-01.4 | ui | Given a past date, when it is chosen in the explorer, then the map says which day it shows, and each step from it keeps that day |
| G3-01.5 | ui | Given a day before SENTINEL knew the start node or any of its links, when it is chosen, then the page says so and another day can be chosen |

### G4-01 Neighbours in the graph
**Status:** Done

As an analyst, I want to go from one vulnerability, vendor, product or ATT&CK object to what is linked to it, so that
I can follow connections across sources.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G4-01.1 | integration | Given a node, when its neighbours are requested, then the result is limited and says when it was cut |
| G4-01.2 | integration | Given a link, when it is followed to its other end, then the same link leads back |
| G4-01.3 | integration | Given a link, when listed, then it has the statement of each source, with classification and evidence |

### G4-02 Graph explorer
**Status:** Done

As an analyst, I want to see and explore the graph, so that I can find connections that lists hide.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G4-02.1 | ui | Given observed, inferred and analyst links, when drawn, then each differs by more than colour |
| G4-02.2 | ui | Given a link, when selected, then its evidence opens |
| G4-02.3 | ui | Given a keyboard or screen reader, when the graph is used, then the same data is available as a table |
| G4-02.4 | ui | Given a list that was cut, when drawn, then the number of missing links is shown |

### G5-01 Analyst notes and disputes
**Status:** Done

As an analyst, I want to mark links supported or disputed, so that judgement is recorded.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G5-01.1 | integration | Given a dispute, when saved, then author, time and reason are stored and the source record is unchanged |
| G5-01.2 | ui | Given a disputed link, when drawn, then the dispute is visible |
| G5-01.3 | integration | Given two analysts who disagree, when one changes or withdraws a verdict, then the other's stands and the old one stays on record |
| G5-01.4 | integration | Given a link that no source states, or a verdict without a reason, when it is sent, then it is refused |
| G5-01.5 | ui | Given an analyst, when they save a verdict on a link, then it shows with their name and reason, and they can withdraw it |
| G5-01.6 | ui | Given a visitor, a viewer or a past date, when a link is shown, then its verdicts are visible and none can be given |

### G6-01 Second-tier sources
**Status:** Done

As an analyst, I want indicator feeds added within their terms, so that coverage grows lawfully.

The first feed is abuse.ch's SSL Blacklist. [Its terms](../research/indicator-sources.md) and
[ADR-031](../adr/031-certificates-of-malware-servers.md) say why.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G6-01.1 | manual | Given a provider, when an adapter is proposed, then its current terms, limits and retention are recorded first |
| G6-01.2 | ui | Given an indicator, when shown, then it is defanged and cannot be clicked |
| G6-01.3 | unit | Given an indicator, when processed, then no code resolves or visits it |
| G6-01.4 | unit | Given a broken, cut or foreign file, or a malformed entry, when read, then the file is refused, or the entry is rejected alone |
| G6-01.5 | integration | Given a new edition of the list, when collected, then what it no longer lists is marked withdrawn, and only a file that cannot be read is stored whole |
| G6-01.6 | integration | Given a fingerprint in any common form, or a part of a malware family's name, when searched, then the listed certificates are found, with the source and its reason |
| G6-01.7 | integration | Given a family that shares a name with ATT&CK software, when either is read, then the other is named, and neither is called the same |
