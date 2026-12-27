# ADR-037: Quantum exposure is judged from names, and unknown is never safe

**Status:** Accepted, 27 December 2026

## Context
SENTINEL Q helps an organisation to plan its move away from cryptography that a large quantum computer would break.
Inventories name algorithms in many ways: `RSA-2048`, `sha256WithRSAEncryption`, `X25519MLKEM768`. Standards and
deadlines change, and most articles about them contradict each other.

## Decision
- A new module, `quantum`, beside `scenarios`. It uses neither a quantum computer nor a prediction of one.
- An algorithm is **classified from its name** by a list of words: vulnerable, hybrid, resistant, not yet standardised,
  symmetric, weak today, or unknown.
- **Every part of a name must be understood** before it counts as anything but vulnerable or unknown. The parts that were not
  understood are listed.
- A hybrid counts as such only if both parts do the same job. A resistant key exchange does not repair a vulnerable
  signature.
- AES and SHA-2 of all approved sizes from 128 bits of strength are not flagged. NIST expects no transition away from
  them ([IR 8547](https://doi.org/10.6028/NIST.IR.8547), section 2.1.3).
- **Standards and deadlines are part of the code**, each with the address of its authority and the day it was checked. A
  deadline also says whom it binds. A change needs the [review](../security/standards-review.md) that story Q2-01 asks
  for.
- Symmetric algorithms, resistant ones and hashes are told apart from "safe": SENTINEL never says safe.

## Consequences
- A name says nothing about keys, configuration or implementation. The result is a start for a plan.
- New names need a new word in the list. Until then they are unknown.
- Somebody has to check the sources again. The page shows when that last happened.

## Alternatives
- The `nistQuantumSecurityLevel` of an inventory. Few tools fill it in, and it is a claim of the tool.
- Collecting the standards automatically. NIST's pages have no interface for it, and a deadline needs reading.
