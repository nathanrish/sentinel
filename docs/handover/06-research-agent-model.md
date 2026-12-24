# SENTINEL LAB — AI Research Agent Operating Model

## Roles
- Research Planner: identifies model gaps and formulates testable questions.
- Mathematical Architect: proposes equations, assumptions, and candidate architectures.
- Code Synthesizer: creates candidate implementations in a sandbox.
- Experiment Runner: executes pinned, resource-limited experiments.
- Statistical Verifier: independently checks leakage, metrics, calibration, and robustness.
- Governance Agent: checks promotion gates and documentation.
- Human reviewer: approves any promotion to shadow or production use.

## Non-negotiable controls
- No production credentials in research sandboxes.
- No unrestricted shell or network access.
- Dependency pinning and execution quotas.
- Immutable experiment logs.
- Dataset and artefact hashes.
- Temporal train/test separation.
- Independent evaluation.
- Human approval for model promotion.

## Success condition
The laboratory succeeds when it accelerates reproducible experimentation and reliably rejects weak ideas—not when it always produces a winning model.
