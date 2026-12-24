# SENTINEL Ω --- Project Handover Packet

**Version:** 1.0\
**Date:** 24 December 2026\
**Status:** Product direction and research architecture baseline\
**Project type:** Browser-based, AI-assisted cyber intelligence research
platform\
**Working tagline:** *Understand the threat landscape. Anticipate what
comes next.*

------------------------------------------------------------------------

## 1. Executive summary

SENTINEL Ω is an ambitious, browser-accessible cyber intelligence
research platform. It combines public cyber-threat intelligence,
vulnerability intelligence, cryptographic and post-quantum readiness
analysis, advanced mathematical modelling, predictive analytics, and an
AI-assisted research laboratory.

The product is not intended to be another SOC dashboard or a thin layer
over public feeds. Its defining capability is a reproducible
intelligence pipeline that:

1.  Collects and normalises public, attributable cyber-intelligence
    data.
2.  Represents entities and relationships across time.
3.  Detects changes, clusters, and potentially meaningful relationships.
4.  Produces probabilistic forecasts with explicit uncertainty.
5.  Simulates defensive scenarios and counterfactuals under stated
    assumptions.
6.  Uses AI agents to propose, implement, and evaluate candidate models
    under strict experimental controls.
7.  Tracks cryptographic exposure and the transition to post-quantum
    cryptography (PQC).

**Core product thesis:** AI should accelerate research engineering and
model discovery; it must not replace mathematical validity, empirical
evaluation, provenance, or human oversight.

### 1.1 Product positioning

**SENTINEL Ω --- AI-assisted mathematical cyber intelligence and
forecasting platform.**

Primary audience: - Cybersecurity researchers and threat analysts. -
Enterprise security and SOC teams. - Security architects evaluating
cryptographic and PQC migration. - Applied ML and security research
practitioners.

Product scope: hybrid cyber intelligence platform, spanning OSINT threat
intelligence, vulnerability intelligence, defensive exposure analysis,
cryptographic readiness, and forecasting.

Technical ambition: research-grade POC with advanced mathematical
methods, graph intelligence, AI-assisted experimentation, and a
high-quality visual interface.

### 1.2 What SENTINEL is not

-   Not an autonomous offensive security platform.
-   Not an exploit framework, credential attack tool, or malware
    execution environment.
-   Not a source of guaranteed predictions.
-   Not a replacement for incident response, vulnerability management,
    or professional security assessment.
-   Not a quantum computer simulator or a claim that current quantum
    computers can break deployed public-key cryptography.
-   Not a system that treats an LLM-generated narrative as verified
    intelligence.

------------------------------------------------------------------------

## 2. Product principles

1.  **Evidence before narrative:** every factual intelligence claim must
    link to source evidence.
2.  **Uncertainty is a first-class output:** show confidence, intervals,
    missingness, and assumptions.
3.  **Correlation is not causation:** distinguish observed associations,
    model hypotheses, and supported causal conclusions.
4.  **Predictions are testable:** timestamp, version, score, and later
    evaluate every forecast.
5.  **Reproducibility:** retain datasets or immutable snapshots, feature
    versions, model versions, code commits, and experiment
    configurations.
6.  **Defensive scope:** asset discovery and exposure analysis must be
    restricted to assets the operator owns or is authorised to assess.
7.  **Cryptographic agility:** use established standards and libraries;
    never invent cryptographic primitives.
8.  **Human approval:** AI-generated models and intelligence assessments
    require review before production use.
9.  **Graceful degradation:** collectors must tolerate rate limits,
    outages, schema changes, and stale feeds.
10. **Free-tier-aware engineering:** start with small datasets,
    scheduled ingestion, compact models, and low-cost deployment; do not
    assume always-on GPU access.

------------------------------------------------------------------------

## 3. Product capabilities and modules

### 3.1 Command Center

A high-signal overview, not a wall of vanity metrics.

-   Current feed health and data freshness.
-   New vulnerabilities and KEV additions.
-   Exploitation-related reporting trends.
-   Emerging indicator clusters.
-   Forecasts requiring analyst review.
-   PQC migration and cryptographic exposure summaries.
-   Model quality, calibration, and drift indicators.
-   Clear distinction between observed events and model-derived
    assessments.

### 3.2 Threat Observatory

-   Search and filter public threat events.
-   Timeline and geographic visualisation where location evidence
    supports it.
-   Show source, collection time, event time, confidence, and
    attribution caveats.
-   Avoid plotting IP geolocation as the physical location of an
    attacker.
-   Show feed coverage and known blind spots.

### 3.3 Vulnerability Intelligence

-   CVE catalogue and enrichment.
-   CVSS vector and score, where available.
-   EPSS score and timestamp.
-   CISA KEV membership and due-date metadata, where available.
-   Affected products and version ranges, with source provenance.
-   Public remediation and vendor advisory links.
-   Historical score and metadata changes when snapshots exist.
-   Prioritisation based on the organisation's authorised asset context,
    if configured.

### 3.4 Threat Relationship Explorer

Represent entities and relationships such as: - CVEs and CWEs. -
Products, vendors, and versions. - Malware families and tools. -
Indicators of compromise (IOCs). - Campaigns and threat groups. - ATT&CK
techniques. - Public reports and source documents.

Every edge must have: - Relationship type. - Source and source URL. -
First-seen and last-seen timestamps, if known. - Confidence or evidence
strength. - Whether it is directly reported, inferred, or
analyst-created.

### 3.5 Threat Actor and Campaign Profiles

-   Publicly documented activity only.
-   Separate attribution claims from independently corroborated facts.
-   Display confidence and competing attribution assessments.
-   Map techniques to MITRE ATT&CK references.
-   Avoid treating aliases as equivalent unless supported by reliable
    sources.

### 3.6 Defensive Exposure Intelligence

-   Passive enrichment and authorised asset inventory.
-   Technology and certificate metadata where legally and technically
    available.
-   CVE-to-product and product-to-asset matching.
-   Exposure status with evidence and last-observed time.
-   No unauthorised scanning or exploitation.
-   Explicit authorisation records and scope boundaries for any active
    assessment integration.

### 3.7 SENTINEL Q --- Quantum and Cryptographic Intelligence

-   Cryptographic asset and dependency inventory.
-   Identify use of RSA, finite-field DH, ECC, ECDH, ECDSA, and other
    relevant schemes where observable.
-   PQC readiness and migration planning.
-   Hybrid key-establishment tracking.
-   Crypto-agility assessment.
-   Data confidentiality lifetime and "harvest now, decrypt later" risk
    analysis.
-   Benchmark approved PQC implementations in isolated test
    environments.
-   Track standards, implementation guidance, vendor roadmaps, and
    migration status.

### 3.8 SENTINEL ORACLE --- Predictive Intelligence

-   Probabilistic forecasts for clearly defined event classes.
-   Multi-horizon forecasts (for example 7, 30, and 90 days where data
    supports them).
-   Forecast intervals and calibrated probabilities.
-   Evidence and model attribution.
-   Scenario analysis with explicit assumptions.
-   Prediction ledger and retrospective scoring.
-   No deterministic claims about future attacks.

### 3.9 SENTINEL LAB --- AI Research Laboratory

-   Generate research hypotheses from model failures and observed data
    gaps.
-   Propose candidate mathematical formulations and architectures.
-   Generate experimental code in isolated workspaces.
-   Build reproducible experiment configurations.
-   Run baselines and candidate models.
-   Evaluate calibration, generalisation, robustness, cost, and latency.
-   Produce experiment reports and retain rejected experiments.
-   Require human approval before a model can be promoted.

------------------------------------------------------------------------

## 4. System architecture

### 4.1 Logical architecture

``` text
PUBLIC DATA SOURCES
  |-- NVD / CVE
  |-- CISA KEV
  |-- FIRST EPSS
  |-- MITRE ATT&CK
  |-- ThreatFox / URLhaus / OTX (subject to terms and credentials)
  |-- GreyNoise / Shodan InternetDB (subject to limits and terms)
  |-- PQC standards and vendor documentation
          |
          v
SOURCE ADAPTERS & SCHEDULED COLLECTORS
  |-- Fetch / pagination / retries / rate limits
  |-- Schema validation
  |-- Source timestamp and retrieval timestamp
  |-- Raw response snapshot and checksum
          |
          v
NORMALISATION & ENTITY RESOLUTION
  |-- Canonical event schema
  |-- Entity identifiers
  |-- Deduplication
  |-- Relationship extraction
  |-- Provenance and confidence
          |
          +-------------------------+
          |                         |
          v                         v
OPERATIONAL DATA STORE       RESEARCH DATASET STORE
  |-- PostgreSQL               |-- Versioned snapshots
  |-- Redis cache/queue        |-- Feature datasets
  |-- Object storage           |-- Experiment artefacts
          |                         |
          v                         v
INTELLIGENCE SERVICES         SENTINEL LAB
  |-- CVE enrichment            |-- Hypothesis generator
  |-- Threat graph              |-- Model/code generator
  |-- PQC assessment             |-- Experiment runner
  |-- Rules and scoring          |-- Evaluator/verifier
  |-- Forecast service           |-- Model registry
          |                         |
          +------------+------------+
                       |
                       v
                API / APPLICATION
                       |
                       v
             REACT + TYPESCRIPT UI
  |-- Command Center
  |-- Vulnerability Explorer
  |-- Threat Graph
  |-- ORACLE Forecasts
  |-- Quantum Readiness
  |-- Research Lab
  |-- Audit and provenance
```

### 4.2 Recommended technology stack

  -----------------------------------------------------------------------
  Layer                   Initial choice          Notes
  ----------------------- ----------------------- -----------------------
  Frontend                React + TypeScript      Browser-first
                                                  application

  UI                      Tailwind CSS +          Consistent design
                          shadcn/ui               system

  Graph visualisation     Cytoscape.js or D3      Choose based on
                                                  interaction needs

  Geospatial              MapLibre GL             Only where location
                                                  data is meaningful

  Backend                 Python + FastAPI        Typed API and ML
                                                  ecosystem

  Numerical research      NumPy, SciPy, JAX       Use JAX selectively

  Deep learning           PyTorch                 Research model
                                                  implementation

  Graph ML                PyTorch Geometric       Temporal/hypergraph
                                                  research may need
                                                  custom layers

  Probabilistic modelling PyMC / NumPyro          Select one initially

  Optimisation            CVXPY / OR-Tools        Baseline solvers first

  Database                PostgreSQL              Primary structured
                                                  store

  Cache and jobs          Redis                   Optional for first
                                                  local/dev iteration

  Object storage          S3-compatible storage   Raw feeds and
                                                  experiment artefacts

  Experiment tracking     MLflow                  Can be deferred until
                                                  experiments grow

  Deployment              Static frontend +       Choose free-tier
                          containerised API       provider after resource
                                                  review
  -----------------------------------------------------------------------

Do not introduce Kafka, Kubernetes, Neo4j, or a large distributed
compute stack in M0. Start with modular services in a single deployable
backend and PostgreSQL. Add infrastructure only when measured
requirements justify it.

------------------------------------------------------------------------

## 5. Data ingestion and public API strategy

### 5.1 Initial source shortlist

  -------------------------------------------------------------------------
  Source           Data                   Initial priority Notes
  ---------------- ----------------- --------------------- ----------------
  NVD API          CVE records and                      P0 API key may
                   enrichment                              improve
                                                           throughput;
                                                           respect limits

  CISA KEV         Known exploited                      P0 Public catalogue
                   vulnerabilities                         

  FIRST EPSS       Exploitation                         P0 Preserve score
                   probability                             date
                   estimates                               

  MITRE ATT&CK     Tactics,                             P0 Version and
                   techniques,                             source snapshot
                   groups, software                        

  CISA advisories  Public advisories                    P1 Parse carefully;
                                                           preserve
                                                           original text

  ThreatFox        IOC intelligence                     P1 API key and
                                                           usage policy

  URLhaus          Malicious URL                        P1 API key/terms
                   intelligence                            may apply

  AlienVault OTX   Community threat                     P1 API key and
                   intelligence                            attribution

  GreyNoise        Internet scanning                    P2 Community limits
                   context                                 

  Shodan           Public host                          P2 Limited data and
  InternetDB       metadata                                update cadence

  PQC standards    FIPS and                             P0 Track
                   transition                              authoritative
                   guidance                                NIST
                                                           publications
  -------------------------------------------------------------------------

**Integration rule:** before implementation, verify each provider's
current API schema, authentication, rate limits, retention rules,
attribution requirements, and permitted use. Publicly reachable does not
mean unrestricted or suitable for commercial redistribution.

### 5.2 Canonical event schema

Minimum common event structure:

``` json
{
  "event_id": "stable-internal-id",
  "event_type": "vulnerability_disclosed",
  "event_time": "2026-12-24T00:00:00Z",
  "observed_at": "2026-12-24T00:05:00Z",
  "source": {
    "name": "source-name",
    "record_id": "source-record-id",
    "url": "https://source.example/record",
    "retrieved_at": "2026-12-24T00:05:00Z",
    "content_hash": "sha256:..."
  },
  "entities": [
    {"type": "cve", "id": "CVE-YYYY-NNNN"}
  ],
  "relationships": [],
  "confidence": {
    "value": null,
    "method": "not_assessed",
    "explanation": "No confidence estimate supplied"
  },
  "classification": "observed",
  "raw_object_ref": "object-store-key",
  "schema_version": "1.0"
}
```

Do not fabricate confidence values. Store source-provided scores
separately from SENTINEL-derived scores.

### 5.3 Ingestion requirements

-   Idempotent collectors.
-   Pagination and incremental sync.
-   Exponential backoff with jitter.
-   Provider-specific rate limiters.
-   Schema validation and dead-letter handling.
-   Raw payload retention where permitted.
-   Content hashes and retrieval timestamps.
-   Deduplication without destroying source-specific records.
-   Feed health and freshness monitoring.
-   Reprocessing support when parsers or schemas change.

------------------------------------------------------------------------

## 6. Mathematical research programme

The platform should support a research portfolio, not an indiscriminate
collection of fashionable algorithms. Each method must have a defined
task, baseline, data requirement, evaluation plan, and failure
criterion.

### 6.1 Temporal heterogeneous graphs and hypergraphs

**Purpose:** represent entities and typed relationships evolving over
time.

Graph: \[ G_t=(V_t,E_t) \]

Hypergraph: \[ `\mathcal{H}`{=tex}\_t=(V_t,`\mathcal{E}`{=tex}\_t) \]

Research questions: - Do temporal graph representations improve link
prediction over static graph baselines? - Do hyperedges capture
multi-entity campaign structure better than pairwise edges? - Can graph
embeddings generalise to newly observed entities? - How sensitive are
results to missing and noisy relationships?

Candidate techniques: - Temporal Graph Networks. - Relational Graph
Convolutional Networks. - Temporal graph attention. - Hypergraph neural
networks. - Graph representation learning. - Community detection. - Link
prediction.

Evaluation: - Temporal holdout link prediction. - Precision@k and
Recall@k. - Mean reciprocal rank. - Calibration of link probabilities. -
Robustness to missing edges. - Leakage checks on time and source
identity.

Do not present a predicted edge as a confirmed relationship.

### 6.2 Neural point processes

**Purpose:** model the timing and clustering of defined event classes.

A multivariate Hawkes process baseline: \[
`\lambda`{=tex}*k(t)=`\mu`{=tex}*k+
`\sum`{=tex}*j`\sum`{=tex}*{t_i\^j\<t}
`\alpha`{=tex}*{kj}e\^{-`\beta`{=tex}*{kj}(t-t_i\^j)} \]

Neural extension: \[
`\lambda`{=tex}*k(t)=f*{`\theta`{=tex},k}(t,`\mathcal{H}`{=tex}\_t) \]

Research questions: - Are events self-exciting or cross-exciting? - Does
a neural model improve held-out likelihood over a Hawkes baseline? -
Does it forecast event counts better than Poisson and seasonal
baselines? - Can it remain calibrated during distribution shifts?

Evaluation: - Held-out log-likelihood. - Time-rescaling diagnostics. -
Count forecast MAE/RMSE where appropriate. - Prediction interval
coverage. - Brier score for event occurrence. - Stability under source
outages.

### 6.3 Bayesian inference and probabilistic programming

**Purpose:** maintain explicit uncertainty and combine evidence
carefully.

Bayes' rule: \[ P(H`\mid `{=tex}E)=`\frac{P(E\mid H)P(H)}{P(E)}`{=tex}
\]

Use hierarchical models where data is sparse across event classes,
sources, or regions. Model source reliability and dependence where
defensible.

Requirements: - Avoid double-counting syndicated reports. - Model
missingness and source selection bias. - Distinguish prior assumptions
from observed likelihood. - Record posterior version and evidence set. -
Provide sensitivity analysis.

### 6.4 Causal inference

**Purpose:** evaluate causal hypotheses and counterfactuals.

Structural causal model: \[ X_i=f_i(PA_i,U_i) \]

Research methods: - Causal DAGs. - Bayesian networks. - Matching and
weighting where assumptions hold. - Difference-in-differences for
suitable quasi-experiments. - Instrumental variables only with
defensible instruments. - Counterfactual estimation. - Sensitivity
analysis for unobserved confounding.

Do not infer causation from temporal ordering or correlation alone.
Every causal analysis must document identification assumptions and
limitations.

### 6.5 Information theory and distribution shift

Shannon entropy: \[ H(X)=-`\sum`{=tex}\_i p_i`\log `{=tex}p_i \]

Jensen-Shannon divergence: \[ JS(P,Q)=`\frac{1}{2}`{=tex}D\_{KL}(P\|M)+
`\frac{1}{2}`{=tex}D\_{KL}(Q\|M),`\quad `{=tex}M=`\frac{P+Q}{2}`{=tex}
\]

Potential applications: - Changes in event-type distribution. - Source
composition drift. - Indicator distribution changes. - Model input
drift. - Threat graph structural changes.

Use robust baselines and account for changing feed coverage. An increase
in feed volume can look like a threat surge even when underlying
activity has not changed.

### 6.6 Optimal transport

Wasserstein distance: \[ W_p(`\mu`{=tex},`\nu`{=tex})= `\left`{=tex}(
`\inf`{=tex}\_{`\pi`{=tex}`\in`{=tex}`\Pi`{=tex}(`\mu`{=tex},`\nu`{=tex})}
`\int `{=tex}d(x,y)\^p,d`\pi`{=tex}(x,y) `\right`{=tex})\^{1/p} \]

Potential application: compare historical and current distributions of
threat events or graph representations. Select meaningful ground metrics
and test against simpler divergence measures.

### 6.7 Conformal prediction

Purpose: produce prediction sets or intervals with coverage guarantees
under stated assumptions.

Research: - Split conformal for initial offline evaluation. -
Rolling/adaptive conformal for temporal data. - Class-conditional and
group-conditional coverage. - Coverage under distribution shift.

Do not claim universal guarantees under arbitrary non-stationary cyber
data. Measure empirical coverage on temporally held-out data.

### 6.8 Decision theory and optimisation

Expected loss: \[ EL(a)=`\sum`{=tex}\_s P(s`\mid `{=tex}E)L(a,s) \]

Use decision models to compare defensive actions under uncertainty.

PQC migration planning can be expressed as a constrained optimisation
problem: \[ `\min`{=tex}\_x `\sum`{=tex}\_i C_i x_i \] subject to risk
reduction, dependency, deadline, and capacity constraints.

Use interpretable optimisation baselines before quantum-inspired
methods.

### 6.9 Game theory and adversarial decision modelling

Potential research: - Stackelberg security games. - Bayesian games. -
Partially observable Markov decision processes. - Evolutionary game
dynamics. - Defensive resource allocation.

Keep simulations abstract and defensive. Do not generate operational
attack instructions or executable offensive plans.

------------------------------------------------------------------------

## 7. SENTINEL Q --- quantum and cryptographic intelligence

### 7.1 Threat model

A sufficiently capable fault-tolerant quantum computer could threaten
widely deployed public-key schemes based on integer factorisation and
discrete logarithms through Shor's algorithm. Grover's algorithm offers
a quadratic speedup for unstructured search, affecting the security
margin of symmetric cryptography and hash functions.

Do not imply that currently available quantum computers can break
RSA-2048 or elliptic-curve cryptography at practical scale.

### 7.2 Standards to support

  -----------------------------------------------------------------------
  Standard                Function                SENTINEL use
  ----------------------- ----------------------- -----------------------
  FIPS 203 ML-KEM         Key encapsulation       PQC key establishment
                                                  inventory and testing

  FIPS 204 ML-DSA         Digital signatures      Signature migration
                                                  readiness

  FIPS 205 SLH-DSA        Stateless hash-based    Alternative signature
                          signatures              readiness
  -----------------------------------------------------------------------

Track authoritative NIST publications and subsequent updates. Avoid
hardcoding a migration timetable without an authoritative source and
context.

### 7.3 Cryptographic inventory

For each asset or software component, capture: - Asset identifier and
owner. - Protocol and protocol version. - Key-establishment algorithm. -
Signature algorithm. - Certificate chain and validity. - Key size/curve
where observable. - Library and version where known. - Data
confidentiality lifetime. - Migration dependency. - Evidence source and
last-observed time. - Confidence and unknown fields.

### 7.4 Risk framework

A useful assessment should combine: - Cryptographic algorithm
exposure. - Data sensitivity and confidentiality lifetime. - Required
retention period. - Migration lead time. - Asset criticality. - Vendor
support and interoperability. - Evidence quality.

Mosca-style planning heuristic: \[ X+Y\>Z \]

Where: - (X): required confidentiality lifetime. - (Y): migration
time. - (Z): estimated time until a cryptographically relevant quantum
computer.

This is a planning heuristic, not a forecast of quantum-computer
arrival. Store assumptions and scenario ranges rather than a single
authoritative value.

### 7.5 Cryptographic architecture for SENTINEL itself

Use established, reviewed implementations. Never design custom ciphers
or key exchange.

  -----------------------------------------------------------------------
  Purpose                             Baseline
  ----------------------------------- -----------------------------------
  Transport                           TLS 1.3

  Symmetric authenticated encryption  AES-256-GCM

  Key derivation                      HKDF with an approved hash

  Password storage                    Argon2id

  Classical key agreement             X25519 where appropriate

  PQC key establishment               ML-KEM-768 where supported

  Hybrid key establishment            Standardised, interoperable
                                      X25519 + ML-KEM construction where
                                      supported

  PQC signatures                      ML-DSA-65 where supported

  Key protection                      Managed KMS/HSM
  -----------------------------------------------------------------------

Hybrid protocol details must follow a reviewed standard and supported
implementation. Do not invent a concatenation-and-hash scheme and call
it a secure hybrid protocol.

### 7.6 Envelope encryption

1.  Generate a cryptographically secure random data-encryption key
    (DEK).
2.  Encrypt data using AES-256-GCM with a unique nonce per key.
3.  Wrap the DEK using a KMS/HSM-managed key-encryption key (KEK).
4.  Store ciphertext, nonce, authentication tag, wrapped DEK, key
    identifier, and algorithm version.
5.  Decrypt only after authorisation and audit checks.
6.  Support rotation, revocation, backup recovery, and key versioning.

Never reuse an AES-GCM nonce with the same key. Keep secrets out of
source control, logs, analytics, and client bundles.

------------------------------------------------------------------------

## 8. SENTINEL ORACLE --- forecasting design

### 8.1 Forecast target definition

Every forecast must define: - Event class. - Population or scope. -
Observation window. - Forecast horizon. - Unit of prediction. - Outcome
definition. - Data cutoff time. - Model version. - Probability or
interval. - Evaluation method.

Examples of valid forecast targets: - Probability of at least one
additional public exploitation report for a specified vulnerability
class within 7 days. - Expected count of new CVE disclosures in a
defined category over 30 days. - Probability that a defined event-rate
threshold will be exceeded in a monitored feed over 14 days.

Avoid vague targets such as "probability of a cyberattack next week."

### 8.2 Model ensemble

Initial baselines: - Historical frequency. - Poisson and
negative-binomial models. - Seasonal naive model. - Logistic
regression. - Gradient-boosted trees. - Classical Hawkes process.

Advanced candidates: - Neural Hawkes processes. - Temporal graph
models. - Bayesian hierarchical models. - State-space models. - Survival
models. - Deep ensembles.

Use stacking or Bayesian model averaging only with out-of-fold
predictions and time-respecting validation.

### 8.3 Evaluation

  Dimension                Metric
  ------------------------ -----------------------------------------------------
  Probabilistic accuracy   Brier score, log loss
  Calibration              Reliability diagrams, expected calibration error
  Count forecasts          MAE, RMSE, deviance
  Ranking                  Precision@k, Recall@k
  Event timing             Time-rescaling diagnostics
  Intervals                Coverage and interval width
  Operational value        Alert burden, lead time, analyst usefulness
  Robustness               Performance under source outages and temporal drift

### 8.4 Prediction ledger

Every forecast is immutable once issued, except for an appended
correction record.

Store: - Forecast ID. - Created timestamp. - Data cutoff. - Target and
horizon. - Probability/interval. - Model and feature versions. -
Evidence references. - Assumptions. - Human reviewer and status. -
Outcome observation. - Evaluation score.

This ledger is essential for measuring whether SENTINEL actually
predicts better than simple baselines.

------------------------------------------------------------------------

## 9. SENTINEL LAB --- AI-assisted research engineering

### 9.1 Agent roles

  -----------------------------------------------------------------------
  Agent                   Responsibility          Restrictions
  ----------------------- ----------------------- -----------------------
  Research Planner        Identifies research     Cannot approve its own
                          gaps and creates        results
                          experiment plans        

  Mathematical Architect  Proposes formulations   Must provide
                          and assumptions         derivations and
                                                  references

  Data Scientist          Builds datasets and     Must respect temporal
                          features                boundaries

  Code Synthesizer        Implements candidate    Runs in isolated
                          models                  environment

  Experiment Runner       Executes reproducible   Resource and network
                          tests                   limits

  Statistical Verifier    Audits methodology and  Independent of
                          results                 candidate author

  Model Governance Agent  Checks promotion        Cannot bypass human
                          requirements            approval

  Documentation Agent     Produces experiment     Must cite artefacts and
                          reports                 code versions
  -----------------------------------------------------------------------

### 9.2 Research loop

``` text
OBSERVED MODEL FAILURE
        |
        v
RESEARCH HYPOTHESIS
        |
        v
MATHEMATICAL FORMULATION
        |
        v
EXPERIMENT DESIGN
        |
        v
ISOLATED IMPLEMENTATION
        |
        v
TEMPORAL BACKTEST
        |
        v
INDEPENDENT STATISTICAL REVIEW
        |
        +---- FAIL ----> RECORD NEGATIVE RESULT
        |
        v
HUMAN REVIEW
        |
        v
MODEL REGISTRY / SHADOW DEPLOYMENT
        |
        v
MONITORING AND RETROSPECTIVE EVALUATION
```

### 9.3 Experiment record

Each experiment must include: - Research question. - Hypothesis. -
Mathematical formulation. - Dataset and snapshot hashes. -
Train/validation/test time windows. - Feature definitions. - Baseline
models. - Candidate model. - Hyperparameters and random seeds. - Compute
budget. - Metrics and confidence intervals. - Ablation studies. -
Failure analysis. - Reproduction instructions. - Code commit and
environment lockfile. - Reviewer decision.

### 9.4 AI-generated research safety

-   No unrestricted shell or production credentials.
-   No direct deployment by an agent.
-   No automatic access to arbitrary internet destinations.
-   Dependency pinning and software composition checks.
-   Resource quotas and execution timeouts.
-   Sandboxed execution.
-   Human approval for model promotion.
-   Immutable experiment logs.
-   Treat retrieved documents and feed content as untrusted data and
    never as agent instructions.

------------------------------------------------------------------------

## 10. Data model --- initial entities

Recommended PostgreSQL entities:

  Entity                  Purpose
  ----------------------- ---------------------------------------------
  `sources`               Provider configuration and metadata
  `source_runs`           Collector execution and status
  `raw_records`           Raw source payload references
  `events`                Canonical event records
  `entities`              CVE, product, actor, malware, IOC, asset
  `relationships`         Typed and sourced entity relationships
  `evidence`              Supporting source records and excerpts
  `vulnerabilities`       CVE-specific enrichment
  `indicators`            IOC records and lifecycle
  `assets`                Authorised asset inventory
  `crypto_observations`   Cryptographic dependencies and observations
  `forecasts`             Immutable prediction ledger
  `forecast_outcomes`     Later observed outcomes
  `models`                Model registry metadata
  `experiments`           Research experiment definitions
  `experiment_runs`       Execution results
  `model_metrics`         Evaluation and monitoring
  `users` / `roles`       Identity and permissions
  `audit_events`          Security and governance trail

Use stable source identifiers and unique constraints to support
idempotency. Store timestamps in UTC. Add schema versioning and
migrations from the beginning.

------------------------------------------------------------------------

## 11. API design --- initial contracts

Suggested REST resources:

``` text
GET    /api/v1/health
GET    /api/v1/sources
GET    /api/v1/sources/{source_id}/runs

GET    /api/v1/events
GET    /api/v1/events/{event_id}
GET    /api/v1/entities/{entity_type}/{entity_id}
GET    /api/v1/entities/{entity_id}/relationships

GET    /api/v1/vulnerabilities
GET    /api/v1/vulnerabilities/{cve_id}
GET    /api/v1/vulnerabilities/{cve_id}/evidence

GET    /api/v1/threat-graph
GET    /api/v1/threat-graph/neighbours

GET    /api/v1/forecasts
GET    /api/v1/forecasts/{forecast_id}
GET    /api/v1/forecasts/{forecast_id}/outcome

GET    /api/v1/crypto/inventory
GET    /api/v1/crypto/readiness
GET    /api/v1/crypto/standards

GET    /api/v1/lab/experiments
POST   /api/v1/lab/experiments
GET    /api/v1/lab/experiments/{experiment_id}
POST   /api/v1/lab/experiments/{experiment_id}/review

GET    /api/v1/models
GET    /api/v1/models/{model_id}/metrics
```

All write operations require authentication, authorisation, validation,
rate limits, and audit logging. Experiment execution must be
asynchronous and isolated.

------------------------------------------------------------------------

## 12. UI and experience direction

### 12.1 Visual identity

-   Dark, high-contrast analytical interface.
-   Restrained colour system; red/orange only for meaningful severity
    states.
-   Dense but legible data presentation.
-   Clear separation of observations, inferences, and forecasts.
-   Strong visual hierarchy and keyboard navigation.
-   Avoid decorative "hacker" motifs that reduce credibility.

### 12.2 Main navigation

1.  Command Center
2.  Threat Observatory
3.  Vulnerabilities
4.  Threat Graph
5.  Campaigns and Actors
6.  Exposure Intelligence
7.  Quantum Security
8.  ORACLE Forecasts
9.  SENTINEL LAB
10. Model Registry
11. Data Sources
12. Audit and Settings

### 12.3 Key visualisations

-   Temporal event timeline.
-   Heterogeneous relationship graph.
-   Hypergraph/campaign view.
-   Forecast distribution and prediction intervals.
-   Calibration and reliability plots.
-   Drift monitoring.
-   PQC migration dependency graph.
-   Experiment comparison matrix.
-   Data source freshness and ingestion health.

Every chart must disclose the underlying population, time window, unit,
source, and whether it shows raw observations or model-derived outputs.

------------------------------------------------------------------------

## 13. Security, privacy, and governance

### Application security

-   TLS 1.3.
-   Secure session management.
-   MFA for privileged users.
-   RBAC and least privilege.
-   CSRF protection where applicable.
-   Strict CORS and security headers.
-   Input validation and output encoding.
-   Rate limiting.
-   Dependency scanning.
-   Secrets manager.
-   Audit logging.
-   Encrypted backups.
-   Tested restore procedures.

### Data governance

-   Respect source licences and terms.
-   Minimise personal data collection.
-   Define retention periods.
-   Avoid storing sensitive data unnecessarily.
-   Separate public intelligence from customer-specific asset
    information.
-   Tenant isolation if multi-tenant functionality is introduced.
-   Provide deletion and export processes where required.

### Model governance

-   Model cards.
-   Dataset documentation.
-   Temporal leakage checks.
-   Calibration monitoring.
-   Drift monitoring.
-   Bias and source coverage review.
-   Human approval.
-   Rollback capability.
-   Prediction ledger and auditability.

### Threat intelligence safety

-   Treat IOCs as potentially malicious strings.
-   Never automatically visit, execute, or resolve arbitrary indicators.
-   Defang indicators in analyst-facing text where appropriate.
-   Avoid rendering untrusted HTML.
-   Isolate document parsing.
-   No exploit execution or unauthorised scanning.

------------------------------------------------------------------------

## 14. Testing and scientific validation

### Software testing

-   Unit tests for normalisation, scoring, and transformations.
-   Contract tests for every external provider.
-   Integration tests for ingestion and database transactions.
-   API schema tests.
-   Frontend component and end-to-end tests.
-   Security tests and dependency audits.
-   Migration and backup-restore tests.

### Data quality tests

-   Duplicate detection.
-   Timestamp validity.
-   Schema drift.
-   Source coverage.
-   Missingness.
-   Referential integrity.
-   Relationship provenance.
-   Event-time versus observation-time consistency.

### ML research tests

-   Chronological train/test splits.
-   Rolling-origin backtesting.
-   Baseline comparisons.
-   Leakage detection.
-   Calibration evaluation.
-   Confidence intervals.
-   Ablation studies.
-   Robustness under missing feeds.
-   Distribution-shift evaluation.
-   Reproducibility from pinned artefacts.

### Promotion gates

A candidate model cannot be promoted merely because one metric improves.
It must: 1. Beat a relevant baseline on a predeclared primary metric. 2.
Avoid unacceptable regressions on calibration and robustness. 3. Pass
temporal leakage review. 4. Have reproducible results. 5. Have
documented limitations. 6. Pass independent review. 7. Receive human
approval.

------------------------------------------------------------------------

## 15. Deployment and compute strategy

The project should be cloud-first and browser-accessible, with no
requirement for the user to install a local development environment to
use the deployed application.

### POC deployment shape

-   Static React frontend on a free or low-cost static hosting tier.
-   FastAPI backend on a free/low-cost container or application tier
    where available.
-   PostgreSQL managed service or a small hosted instance.
-   Scheduled ingestion rather than continuous polling.
-   Object storage for compressed snapshots and experiment artefacts.
-   CPU-first model experimentation.
-   Optional GPU only for experiments that justify it.

Free tiers change frequently and may sleep, impose storage limits, or
prohibit certain workloads. Verify current provider terms before
choosing a host. Do not make the architecture dependent on a permanently
free GPU.

### Cost controls

-   Cache provider responses.
-   Use incremental sync.
-   Store compressed raw snapshots.
-   Keep graph scope bounded initially.
-   Batch feature computation.
-   Set experiment quotas.
-   Use small baseline models first.
-   Avoid training large language models.
-   Use external LLM APIs only through a provider abstraction and budget
    controls.

------------------------------------------------------------------------

## 16. M0 implementation plan

**M0 objective:** deliver a working, auditable foundation with real
public vulnerability intelligence and a reproducible first forecasting
experiment.

### M0 scope

**Included** - React + TypeScript application shell. - FastAPI
backend. - PostgreSQL schema and migrations. - Source adapter
interface. - NVD, CISA KEV, EPSS, and MITRE ATT&CK initial
integrations. - Raw record storage and canonical event normalisation. -
Source health and freshness display. - Vulnerability explorer. -
Evidence/provenance view. - Basic threat relationship model. - Baseline
event forecasting notebook or service. - Prediction ledger schema. - CI
checks and deployment skeleton.

**Excluded** - Autonomous model deployment. - Large-scale graph neural
network training. - Active internet scanning. - Exploit analysis or
execution. - Production-grade multi-tenant SaaS. - Claims of predictive
superiority. - Full quantum cryptographic migration scanner.

### Suggested M0 work breakdown

  Workstream                 Deliverable
  -------------------------- ------------------------------------------
  Product and architecture   ADRs, scope, threat model
  Backend foundation         FastAPI app, configuration, logging
  Data layer                 PostgreSQL schema, migrations
  Ingestion                  Four source adapters
  Normalisation              Canonical event schema
  Frontend                   Navigation and design system
  Vulnerability UI           Search, filters, detail and evidence
  Observability              Collector health, logs, metrics
  Research foundation        Dataset snapshot and baseline evaluation
  Quality                    Tests, CI, deployment documentation

### M0 acceptance criteria

-   Collectors can run repeatedly without creating duplicate records.
-   Provider errors and rate limits are handled.
-   Every displayed vulnerability has a traceable source.
-   Source freshness is visible.
-   CVSS, EPSS, and KEV are displayed as distinct source signals.
-   Missing data is not silently converted to zero.
-   The application works in a browser.
-   Database migrations and backup/restore instructions exist.
-   A chronological baseline experiment can be reproduced.
-   No model forecast is presented as a verified fact.

------------------------------------------------------------------------

## 17. Architecture decision records (ADRs)

### ADR-001: Modular monolith for initial backend

**Decision:** Start with a modular FastAPI backend, not microservices.\
**Reason:** Lower operational complexity, easier deployment, and
sufficient scale for POC.\
**Revisit when:** Independent scaling or deployment boundaries are
demonstrated.

### ADR-002: PostgreSQL as primary database

**Decision:** Use PostgreSQL for structured intelligence, relationships,
provenance, and experiment metadata.\
**Reason:** Mature relational integrity, indexing, JSON support, and low
operational burden.\
**Revisit when:** Graph workloads demonstrably exceed relational query
capabilities.

### ADR-003: Raw data and canonical data are separate

**Decision:** Preserve source payloads where permitted and normalise
into versioned canonical records.\
**Reason:** Reprocessing, auditability, and provenance.

### ADR-004: Time-aware evaluation is mandatory

**Decision:** Use chronological splits and rolling-origin evaluation for
forecasting.\
**Reason:** Random splits can leak future information into training.

### ADR-005: AI-generated models require independent verification

**Decision:** Research agents cannot approve or deploy their own
candidate models.\
**Reason:** Prevent self-evaluation, hidden leakage, and unsupported
claims.

### ADR-006: Established cryptography only

**Decision:** Use vetted standards and libraries; do not design
proprietary encryption.\
**Reason:** Cryptographic design and protocol errors can compromise the
entire platform.

### ADR-007: PQC is a first-class domain

**Decision:** Build cryptographic inventory and migration intelligence
as a distinct module.\
**Reason:** Long-lived data and cryptographic dependencies require
proactive transition planning.

### ADR-008: Free-tier-aware, CPU-first deployment

**Decision:** Design for constrained compute and scheduled ingestion.\
**Reason:** Keeps the POC accessible and avoids premature infrastructure
commitments.

### ADR-009: Forecasts are immutable records

**Decision:** Store issued forecasts and append outcome evaluations
rather than overwriting history.\
**Reason:** Honest retrospective performance measurement.

### ADR-010: Defensive-only exposure analysis

**Decision:** Restrict asset assessment to authorised scope and passive
enrichment by default.\
**Reason:** Safety, legality, and product trust.

------------------------------------------------------------------------

## 18. Risks and mitigations

  -----------------------------------------------------------------------
  Risk                    Consequence             Mitigation
  ----------------------- ----------------------- -----------------------
  Public feed outages     Incomplete intelligence Cache, retries,
                                                  freshness indicators

  Source bias             Misleading forecasts    Coverage analysis and
                                                  source-aware models

  Temporal leakage        Inflated model          Time-based splits and
                          performance             independent review

  Correlated sources      Double-counted evidence Source lineage and
                                                  dependence modelling

  Sparse labels           Weak supervised         Unsupervised methods,
                          learning                careful weak labels,
                                                  uncertainty

  Concept drift           Degrading forecasts     Drift monitoring and
                                                  rolling evaluation

  LLM hallucination       False intelligence      Retrieval citations and
                          claims                  deterministic evidence
                                                  checks

  Agent-generated         Platform compromise     Sandboxing, review,
  insecure code                                   tests, pinned
                                                  dependencies

  Free-tier constraints   Unreliable deployment   CPU-first design and
                                                  provider abstraction

  Over-engineering        Delayed working product M0 scope gates and
                                                  measured complexity

  PQC interoperability    Broken connections      Standards-based
                                                  implementations and
                                                  staged testing

  Misleading geolocation  Incorrect attribution   Show source and
                                                  geolocation uncertainty
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 19. Research success criteria

SENTINEL should be judged on evidence, not the number of algorithms
implemented.

### Product success

-   Reliable public-feed ingestion.
-   Useful vulnerability prioritisation.
-   Clear source provenance.
-   Analyst-friendly graph exploration.
-   Useful PQC readiness inventory.
-   Reproducible forecast history.

### Research success

-   At least one advanced model evaluated against meaningful baselines.
-   Demonstrated improvement on a predeclared task, or a documented
    negative result.
-   Calibrated uncertainty assessment.
-   Robustness analysis under missing feeds and temporal drift.
-   Reproducible experiment artefacts.
-   Independent review of claims.

### AI research-lab success

-   An agent-generated hypothesis becomes a reproducible experiment.
-   The system can reject a weak candidate.
-   A successful candidate can be reproduced from stored artefacts.
-   Model promotion remains human-controlled.

**A negative result is a valid research outcome.** The lab is successful
when it improves the quality and speed of experimentation, not when
every generated idea wins.

------------------------------------------------------------------------

## 20. Recommended build sequence

1.  Freeze the canonical event and provenance schemas.
2.  Create repository structure, development conventions, and CI.
3.  Implement FastAPI and PostgreSQL foundations.
4.  Build NVD, KEV, EPSS, and ATT&CK adapters.
5.  Build vulnerability explorer and evidence view.
6.  Implement event and relationship graph data model.
7.  Create historical snapshots and a simple baseline forecast.
8.  Add immutable prediction ledger and evaluation.
9.  Add SENTINEL Q inventory and PQC standards catalogue.
10. Build the first temporal graph research experiment.
11. Add the isolated SENTINEL LAB experiment workflow.
12. Expand ORACLE only after baseline evaluation is reliable.

------------------------------------------------------------------------

## 21. Repository structure proposal

``` text
sentinel/
├── apps/
│   ├── web/                       # React + TypeScript
│   └── api/                       # FastAPI entry point
├── services/
│   ├── ingestion/
│   │   ├── adapters/
│   │   ├── scheduling/
│   │   └── validation/
│   ├── intelligence/
│   │   ├── vulnerabilities/
│   │   ├── indicators/
│   │   ├── relationships/
│   │   └── prioritisation/
│   ├── oracle/
│   │   ├── forecasting/
│   │   ├── calibration/
│   │   ├── scenarios/
│   │   └── ledger/
│   ├── quantum/
│   │   ├── inventory/
│   │   ├── standards/
│   │   ├── readiness/
│   │   └── migration/
│   └── lab/
│       ├── agents/
│       ├── experiments/
│       ├── sandbox/
│       ├── evaluation/
│       └── registry/
├── research/
│   ├── datasets/
│   ├── notebooks/
│   ├── baselines/
│   ├── temporal_graphs/
│   ├── point_processes/
│   ├── causal_models/
│   └── reports/
├── packages/
│   ├── schemas/
│   ├── clients/
│   └── shared/
├── migrations/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contracts/
│   ├── security/
│   └── research/
├── infra/
│   ├── deployment/
│   └── observability/
├── docs/
│   ├── product/
│   ├── architecture/
│   ├── adr/
│   ├── api/
│   ├── research/
│   ├── security/
│   └── operations/
├── .github/
│   └── workflows/
├── pyproject.toml
├── package.json
└── README.md
```

------------------------------------------------------------------------

## 22. Handover instructions for the implementation AI

Use this packet as the product and architecture baseline. Do not start
by generating the entire platform in one pass.

### First assignment

Produce the M0 engineering specification and implementation backlog.

Required outputs: 1. System context and container diagrams. 2. Detailed
component/module contracts. 3. PostgreSQL ERD and migration plan. 4.
Canonical event and provenance schemas. 5. API adapter contracts for
NVD, CISA KEV, EPSS, and MITRE ATT&CK. 6. API endpoint request/response
schemas. 7. Authentication and security design. 8. Frontend route and
component architecture. 9. CI/CD and deployment plan. 10. Test strategy
and M0 acceptance checklist. 11. Initial ADRs with alternatives and
trade-offs. 12. Prioritised backlog with dependencies and definition of
done.

### Working rules for the implementation AI

-   Read this handover completely before proposing implementation.
-   Identify contradictions, missing decisions, and external API
    uncertainties.
-   Verify current provider documentation before writing adapters.
-   Do not invent endpoints, fields, or API limits.
-   Keep source observations distinct from derived assessments.
-   Do not add dependencies without explaining why.
-   Do not introduce microservices prematurely.
-   Build a vertical slice before expanding the platform.
-   Keep the application runnable at every milestone.
-   Use synthetic data only where clearly labelled.
-   Do not fabricate benchmark results or research citations.
-   Keep all experiments reproducible.
-   Never allow an AI agent to promote its own model.
-   Preserve defensive-only scope.

### Definition of a successful first handover

The receiving AI should be able to turn this packet into: - An
actionable M0 backlog. - A coherent repository skeleton. - A working
ingestion-to-UI vertical slice. - A reproducible first research
experiment. - A deployment that can be accessed through a browser.

------------------------------------------------------------------------

## 23. Final product statement

**SENTINEL Ω is an AI-assisted mathematical cyber intelligence research
platform that observes the public threat landscape, models its evolving
relationships, evaluates cryptographic and post-quantum exposure, and
develops evidence-backed forecasts through reproducible
experimentation.**

Its differentiator is not that it uses the most complicated mathematics
available. Its differentiator is that it can systematically discover
where mathematical complexity is useful, implement candidate methods,
test them against strong baselines, quantify uncertainty, and retain
only what works.

**Build the evidence pipeline first. Build the mathematics on top of
trustworthy evidence. Build the autonomous research laboratory only
after the evaluation foundation is sound.**
