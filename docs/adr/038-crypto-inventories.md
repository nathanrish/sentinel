# ADR-038: Cryptographic inventories need an authorisation, and their plan is a range

**Status:** Accepted, 27 December 2026

## Context
A plan for the move to post-quantum cryptography starts with what is in use. Scanners write that down as a CycloneDX
bill of materials. Such a list shows where an organisation is weak, and nobody can say when a quantum computer will be
able to break today's algorithms.

## Decision
**Inventory**
- SENTINEL **reads CycloneDX 1.6 and 1.7 in JSON** and scans nothing itself.
- An import names the owner, who allowed it, for what and since when. **Without an authorisation that covers the day of
  the import it is refused.** SENTINEL records this statement and cannot check it.
- Only the facts that SENTINEL uses are kept, and an inventory never changes. A new import is a new inventory.
- A missing fact is stored as unknown and lowers the completeness. A protocol or certificate is as exposed as its worst
  known part. A TLS 1.3 suite says nothing about the key exchange, so without its groups it is unknown.
- **Only analysts can read inventories and their plans**, because any Google account can become a viewer.

**Plan**
- The years left are the horizon, less the years that data must stay secret, less the years that the move takes
  (Mosca's inequality). All three are ranges given by the analyst, with a reason for the horizon. SENTINEL suggests no
  horizon.
- **The result is a range of years**: too late, depends on the assumptions, unknown or in time. Secrecy does not count for
  signatures, since a signature cannot be forged in the past.
- A system moves after everything it needs, also if the need goes through a system that stays. Among those that can move,
  the most urgent goes first. A system is as urgent as the most urgent one that waits for it.
- If systems need each other in a circle, the plan shows the circle and no order.
- What is weak today, what is unknown and what the inventory ties to no system is listed beside the plan. None of it is
  ever counted as safe. Scanners of source code often name algorithms without saying which system uses them.
- A plan is computed on request and not saved.

## Consequences
- Tried on 27 December 2026 with published inventories that this repository does not contain: those of liboqs and of
  Cosmian's key management server, and examples of the PKI Consortium for Keycloak.
- The plan is as good as the inventory. A system that a scanner missed is missing here as well.
- Long-lived signatures, such as those of contracts or firmware, need a separate look: how long they must be trusted is
  not part of the calculation.
- CycloneDX 2.0 is refused. It names its fields differently and needs a reader of its own.
- There is no way yet to delete an inventory. An owner who wants that needs a database administrator.

## Alternatives
- Active scanning of networks or code. It needs permissions and tools of its own, and good open-source scanners exist.
- Published estimates of the quantum horizon as a default. They would look like a forecast of SENTINEL.
- One score per system. It would hide the assumptions.
