# M1 stories: graph intelligence

Gate: a hand-checked sample shows at least 95% correct entity merges, and every link opens its evidence.

### G1-01 Accounts and roles
**Status:** Planned

As an administrator, I want named users with roles, so that edits are attributable.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G1-01.1 | integration | Given no session, when a write is attempted, then it returns 401 |
| G1-01.2 | integration | Given a viewer, when they attempt an analyst action, then it returns 403 and is audited |
| G1-01.3 | integration | Given an administrator without a second factor, when they sign in, then they must enrol one before continuing |
| G1-01.4 | integration | Given a cross-site request, when it attempts a write, then it is refused |

### G2-01 Entity resolution
**Status:** Planned

As an analyst, I want duplicate vendors, products and groups merged, so that the graph is not fragmented.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G2-01.1 | unit | Given names differing only in case, spacing or legal suffix, when compared, then they are proposed as one entity |
| G2-01.2 | unit | Given two distinct products with similar names, when compared, then they are not merged automatically |
| G2-01.3 | integration | Given a merge, when it is reversed, then both entities and all their links return as before |
| G2-01.4 | manual | Given a random sample of 200 merges, when checked by hand, then at least 95% are correct |

### G2-02 Actor aliases
**Status:** Planned

As an analyst, I want aliases kept as claims, so that disputed identities are not presented as settled.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G2-02.1 | integration | Given an alias stated by one source, when shown, then that source is named and the entities stay separate |
| G2-02.2 | integration | Given sources that disagree, when shown, then both claims appear |

### G3-01 Relationship history
**Status:** Planned

As an analyst, I want links over time, so that I can see what was known on a date.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G3-01.1 | integration | Given a past date, when the graph is requested, then only links known by then are returned |
| G3-01.2 | integration | Given a source that withdraws a link, when it is collected, then the link closes and its history stays |

### G4-01 Graph explorer
**Status:** Planned

As an analyst, I want to explore neighbours, so that I can follow connections.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G4-01.1 | integration | Given a node, when its neighbours are requested, then the result is limited and says when it was cut |
| G4-01.2 | ui | Given observed, inferred and analyst links, when drawn, then each differs by more than colour |
| G4-01.3 | ui | Given a link, when selected, then its evidence opens |
| G4-01.4 | ui | Given a keyboard or screen reader, when the graph is used, then the same data is available as a table |

### G5-01 Analyst notes and disputes
**Status:** Planned

As an analyst, I want to mark links supported or disputed, so that judgement is recorded.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G5-01.1 | integration | Given a dispute, when saved, then author, time and reason are stored and the source record is unchanged |
| G5-01.2 | ui | Given a disputed link, when drawn, then the dispute is visible |

### G6-01 Second-tier sources
**Status:** Planned

As an analyst, I want indicator feeds added within their terms, so that coverage grows lawfully.

| Case | Level | Given, when, then |
| --- | --- | --- |
| G6-01.1 | manual | Given a provider, when an adapter is proposed, then its current terms, limits and retention are recorded first |
| G6-01.2 | ui | Given an indicator, when shown, then it is defanged and cannot be clicked |
| G6-01.3 | unit | Given an indicator, when processed, then no code resolves or visits it |
