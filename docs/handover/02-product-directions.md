# SENTINEL Ω — Product Ideas & Differentiators

## Product thesis

SENTINEL Ω should be a research-grade cyber intelligence platform that converts public, attributable observations into traceable relationships, probabilistic assessments, defensive scenarios, and testable forecasts. Its differentiator is not the number of charts or algorithms; it is the quality of its evidence pipeline and its ability to test new modelling approaches.

## Core product ideas

### 1. Evidence-first threat intelligence
- Every event, entity, and relationship carries source provenance.
- Separate direct observations, source claims, analyst assessments, and model inferences.
- Track event time separately from collection time.
- Show source freshness, missingness, and known coverage limitations.

### 2. Temporal threat graph
- Model vulnerabilities, products, malware, indicators, campaigns, actors, techniques, and reports.
- Store first-seen/last-seen timestamps and relationship provenance.
- Add temporal graph and hypergraph research only after a reliable canonical graph exists.
- Make uncertain links visually distinct from confirmed source-reported links.

### 3. ORACLE predictive intelligence
- Forecast narrowly defined event classes over explicit horizons.
- Display calibrated probabilities or prediction intervals, not unsupported certainty.
- Compare neural models with simple statistical baselines.
- Keep an immutable prediction ledger and score forecasts after outcomes become observable.

### 4. SENTINEL Q — quantum and cryptographic intelligence
- Inventory observable cryptographic dependencies.
- Map RSA/ECC and other vulnerable dependencies to migration workstreams.
- Track ML-KEM, ML-DSA, and SLH-DSA adoption.
- Model data confidentiality lifetime, migration duration, and dependency constraints.
- Provide cryptographic agility and PQC readiness reporting.

### 5. SENTINEL LAB — AI research laboratory
- Detect model weaknesses and generate research hypotheses.
- Propose mathematical formulations and experimental architectures.
- Generate candidate code in isolated sandboxes.
- Run reproducible experiments against predeclared baselines.
- Require independent statistical review and human promotion approval.

## Additional future ideas

1. **Threat ecology maps:** visualise how campaigns, vulnerabilities, malware families, and infrastructure co-occur over time.
2. **Source reliability modelling:** estimate source coverage, latency, duplication, and historical reliability without equating popularity with truth.
3. **Forecast calibration monitor:** show reliability diagrams, Brier score, log loss, interval coverage, and performance by event class.
4. **Counterfactual defensive planner:** compare patching, segmentation, monitoring, and key migration options under explicit assumptions.
5. **PQC migration optimiser:** prioritise cryptographic dependencies using risk reduction, migration cost, service criticality, and dependency constraints.
6. **Model drift observatory:** detect when input distributions, feed coverage, or predictive performance change.
7. **Research reproducibility vault:** preserve dataset hashes, source snapshots, code commits, seeds, environment lockfiles, and experiment reports.
8. **Intelligence brief builder:** generate a structured briefing with evidence links, uncertainty, competing hypotheses, and analyst edits.
9. **Threat timeline replay:** replay what the platform knew at a past point in time to test whether a forecast was genuinely prospective.
10. **Analyst feedback loop:** let analysts mark relationships and assessments as supported, disputed, or unknown; retain the feedback provenance.
11. **Multi-model disagreement monitor:** surface cases where Bayesian, temporal, graph, and baseline models disagree significantly.
12. **Defensive tabletop simulator:** model abstract attacker-defender scenarios for resource allocation and resilience planning, without generating operational attack instructions.

## High-value signature features

### A. Prediction ledger
Every forecast is timestamped and immutable. The system records its target, horizon, probability, model version, evidence set, and later outcome. This is the foundation for measuring actual forecasting skill.

### B. Evidence graph with uncertainty
The graph should distinguish confirmed facts, source-reported claims, analyst hypotheses, and model-predicted links. This prevents visually persuasive but unsupported associations.

### C. AI research loop
An AI system can propose a model, but a separate evaluator must test it against time-aware baselines. The AI cannot grade its own work or promote its own candidate.

### D. Cryptographic dependency graph
Connect applications, protocols, libraries, certificates, key-exchange methods, signatures, data sensitivity, and migration blockers. This is more useful than a simple “quantum readiness percentage.”

## Ideas to defer

- A universal “global cyberattack probability” score.
- Unverified attribution of activity to nation states or named threat actors.
- Autonomous active scanning of arbitrary internet hosts.
- Custom encryption algorithms or home-grown hybrid key exchange.
- Quantum computing claims unsupported by current cryptographic engineering evidence.
- Large-scale GNN training before data quality and baselines are established.
- Microservices, Kafka, Kubernetes, or a dedicated graph database before workload evidence requires them.
