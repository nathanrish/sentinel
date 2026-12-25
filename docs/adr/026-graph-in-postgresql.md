# ADR-026: The graph is read from PostgreSQL, one step at a time

**Status:** Accepted, 25 December 2026

## Context
An analyst follows links: from a CVE to the technique it is used with, to the groups that use that technique. The
links are already stored, each in the table that suits its source. A graph database would hold them a second time.

## Decision
- **No second database and no table of all links.** One module, `intelligence/graph.py`, asks the existing queries
  and gives their answers one form: node, relation, direction, and the statement of each source.
- **One step per request.** `GET /api/v1/graph/{type}/{key}` lists the neighbours of one node, by type. The reader
  chooses where to go next.
- **At most 100 links for each type of node,** with the total and whether the list was cut.
- A link carries what each source says, its classification and its evidence. SENTINEL draws no conclusion from a
  path. That a CVE is used with a technique, and a group uses the technique, does not mean that the group uses the
  CVE.

- **A link holds for a period:** from when SENTINEL first found it until its source no longer states it. With
  `?on=2027-01-31` the endpoint lists what SENTINEL knew at the end of that day. This is not what was true then: a
  source may have stated a link long before, or later. Names are always today's.

## Consequences
- Nothing is known before the first collection. ATT&CK links count from when their release was loaded.
- With all real data, each of the nodes tried answered in under 0.1 seconds. The largest was Microsoft, with 397
  vulnerabilities and 345 products.
- Questions about paths of any length, or about the shape of the whole graph, need more than this. Such an analysis
  can load the links into memory, since they number in the tens of thousands.

## Alternatives
- Neo4j. No free hosting fits this project's limits, and two databases must be kept in step.
- PostgreSQL's recursive queries for several steps at once. After two steps from a common technique almost
  everything is connected, which tells a reader nothing.
