# ADR-039: Untrusted research code runs in a locked-down container

**Status:** Accepted, 27 December 2026

## Context
In the research lab, language models will write programs that train and test forecasting models. Such code can be wrong or
follow instructions hidden in the data that its author read. It must reach neither the network nor any secret.

## Decision
- **Every program runs in a new container** that is removed afterwards. The sandbox calls Docker's command line, which
  Podman also offers, so there is no new package.
- **No network at all**, not even to the host. Data goes in as files that cannot be changed. Results come out as text.
- **Nothing of the host**: no environment variables, no directories but the input, no Docker socket. Docker's client hands
  the proxy settings of its user to every container, so the sandbox empties them.
- The program runs as `nobody` without capabilities and cannot gain any. It can write only to a small `/tmp` in memory,
  from which nothing can be executed directly.
- **Limits** on time, memory, processes, processor, disk and output. A program that breaks the limit on time, memory or
  output is stopped, and the record says which. A process too many is refused.
- The record holds the exact image, so that a run can be repeated.
- The image `sentinel-lab` holds NumPy, SciPy and scikit-learn in the versions of the lockfile, and nothing of SENTINEL.
- **A sandbox that fails is an error and never a result.**

## Consequences
- The lab does not run on the hosted site, which has no containers. It runs on a researcher's computer or on a server.
- A container shares the kernel of its host. **It is no protection against an attacker who holds an unknown flaw of the
  kernel.** On a computer with secrets, gVisor should be used, which the sandbox accepts as its `runtime`. That has not been
  tested yet.
- Whoever may call Docker is as powerful as the administrator. Only the lab's own code calls it, never the untrusted
  program.

## Alternatives
- Limits inside Python, such as a list of allowed modules. They have been broken again and again.
- `bubblewrap` or `nsjail`. They start faster, but need Linux and more own code for limits.
- Virtual machines such as Firecracker. They isolate better, but need hardware support that most hosted servers lack.
- WebAssembly. scikit-learn runs there only in part.
