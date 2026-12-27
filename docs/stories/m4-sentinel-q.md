# M4 stories: SENTINEL Q

Gate: one real inventory yields a prioritised plan, with unknowns shown as unknown.

### Q1-01 Cryptographic inventory
**Status:** Done

As a security architect, I want to import what cryptography we use, so that I know our exposure.

| Case | Level | Given, when, then |
| --- | --- | --- |
| Q1-01.1 | contract | Given a CycloneDX cryptographic bill of materials, when imported, then algorithms, protocols and certificates map correctly |
| Q1-01.2 | integration | Given a field that is absent, when saved, then it is unknown and lowers completeness |
| Q1-01.3 | integration | Given an asset with no authorisation record, when imported, then it is refused |
| Q1-01.4 | integration | Given an imported inventory, when a viewer or a stranger asks for it or for its plan, then it is refused |
| Q1-01.5 | integration | Given an imported inventory, when anything tries to change or delete it, then the database refuses |
| Q1-01.6 | ui | Given an analyst with a bill of materials and an authorisation, when they import it, then the inventory opens |
| Q1-01.7 | ui | Given a file that cannot be read, when it is imported, then the reason is shown and nothing is lost |
| Q1-01.8 | ui | Given a viewer or a stranger, when they open the page, then it says who may read inventories and asks for none |

### Q2-01 Standards catalogue
**Status:** Done

As a security architect, I want current standards tracked, so that advice has an authority.

| Case | Level | Given, when, then |
| --- | --- | --- |
| Q2-01.1 | integration | Given FIPS 203, 204 and 205, when shown, then each links to NIST with its status and date |
| Q2-01.2 | manual | Given a migration deadline, when added, then an authoritative source is attached |
| Q2-01.3 | ui | Given the catalogue, when shown, then each deadline names whom it binds and links to its source |

### Q3-01 Exposure assessment
**Status:** Done

As a security architect, I want vulnerable public-key use identified, so that it can be planned for.

| Case | Level | Given, when, then |
| --- | --- | --- |
| Q3-01.1 | unit | Given RSA, DH, ECDH and ECDSA, when classified, then all are quantum-vulnerable |
| Q3-01.2 | unit | Given AES-256 or SHA-384, when classified, then it is not flagged for replacement |
| Q3-01.3 | unit | Given an unknown algorithm, when classified, then it is unknown and not safe |
| Q3-01.4 | unit | Given a hybrid, an algorithm without a finished standard or one that is weak today, when classified, then each is told apart |
| Q3-01.5 | ui | Given names that a user enters, when shown, then each says what it means, and none is called safe |
| Q3-01.6 | ui | Given names in the address, when it opens, then the same names are shown |

### Q4-01 Lifetime planning
**Status:** Done

As a security architect, I want data lifetime weighed against migration time, so that long-lived data goes first.

| Case | Level | Given, when, then |
| --- | --- | --- |
| Q4-01.1 | unit | Given a range for the quantum horizon, when assessed, then the result is a range and not a date |
| Q4-01.2 | ui | Given a result, when shown, then its assumptions can be edited and it says it does not predict quantum computers |
| Q4-01.3 | ui | Given years that nobody entered, when planned, then the system is shown as unknown and not as in time |

### Q5-01 Migration plan
**Status:** Done

As a security architect, I want ordered workstreams, so that dependencies do not block us.

| Case | Level | Given, when, then |
| --- | --- | --- |
| Q5-01.1 | unit | Given dependent components, when planned, then no step comes before one it needs |
| Q5-01.2 | unit | Given a dependency cycle, when planned, then the cycle is reported |
| Q5-01.3 | integration | Given an inventory with systems that say nothing about their cryptography, when planned, then they are listed as unknown beside the steps |
| Q5-01.4 | unit | Given an exposed algorithm that the inventory ties to no system, when planned, then it is listed as not covered by a step |
| Q5-01.5 | ui | Given a plan, when shown, then its steps stand in order, and what is weak, unknown or not covered stands beside them |
| Q5-01.6 | ui | Given a dependency cycle, when shown, then the page names the systems that have to move together |
