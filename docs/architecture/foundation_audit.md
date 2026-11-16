# TSI foundation audit

Status: Phase 1 deliverable, for review. **No project code was modified.**
Date: 2026-11-14
Scope: `tsi.zip` as received (42 files). Phase 2 (literature research) has not been done yet; see section 9.

## 0. How to read this document

Every statement is tagged by how I know it:

- **[Verified]**: observed directly in the archive or by running the project's own tooling.
- **[Judgement]**: my engineering assessment. Reasonable people could disagree.
- **[Hypothesis]**: depends on research or experiments that have not been done yet.

## 1. What was inspected and executed

All files were read. The project was then copied to a scratch directory and its own quality gates were run there, so the original is untouched.

| Check | Result |
|---|---|
| `ruff check` | pass [Verified] |
| `ruff format --check` | pass, 33 files [Verified] |
| `mypy` (strict, pydantic plugin) | pass, 20 source files [Verified] |
| `lint-imports` | 2 contracts kept, 0 broken [Verified] |
| `pytest` (unit + architecture) | 43 passed, 1 integration test deselected by design [Verified] |
| Integration test (PostgreSQL) | not run: needs Docker, unavailable in my sandbox [Verified] |
| `uv.lock` present | no [Verified] |
| Any use of `uv` in project, scripts or docs | none (`pip` + `venv` throughout) [Verified] |

Size, to calibrate expectations:

| Item | Amount |
|---|---|
| Python source | 100 lines (settings, logging, empty `__init__` files) |
| Python tests | 662 lines (of which ~340 are the architecture-rule engine and its self-tests) |
| Markdown | ~2,200 words (README, 5 ADRs, overview, research rules) |
| Domain code | none |
| Module packages that actually exist | none. `intelligence`, `temporal`, `prediction`, `evaluation` are directories holding only a README. `device_management`, `data_ingestion`, `simulation` do not exist yet, although the overview calls them milestone 1. |

**Consequence [Judgement]:** the "foundation" is tooling, a boundary-enforcement mechanism, and a set of design decisions. There is almost no code to preserve or destroy. The real question is whether the *plan* is right, and that is where most findings sit.

## 2. Verdict in brief

It is a well-built starting point for **engineering hygiene** and a poor starting point for **the scientific question**. [Judgement]

- The tooling, the discipline of the ADRs, and the ground-truth isolation idea are good and should stay.
- The milestone-1 plan builds an IoT telemetry pipeline (devices, ingestion, REST APIs, Postgres) *before* any intelligence mechanism exists. That inverts the order your own master prompt asks for ("build the scientific foundation before building the product").
- The module decomposition and the domain vocabulary bake in assumptions (scalar physical metrics from "devices", detection and forecasting as separate modules) that I expect to conflict with the interconnected-systems ambition. Relationships between entities, the core of "interconnected", appear nowhere in the milestone-1 design.
- `uv` is not used at all, which contradicts a mandatory requirement. This is easy to fix.

## 3. What is good and should remain

1. **Architecture tests with self-checks** (`tests/architecture/`) [Verified]. The rule engine parses imports with `ast`, and a separate test file feeds it 20 synthetic violating trees and one compliant tree to prove each rule fires. That is more rigorous than most projects: it guards against the classic failure where a boundary test silently checks nothing. Keep as is.
2. **Explicit module dependency graph** (`MODULE_DEPENDENCIES`) with cycle detection and an "unregistered module" rule. Keep. The graph contents will change (section 6), the mechanism will not.
3. **Ground-truth isolation as a design principle** (ADR-0002). The idea that the intelligence side must never be able to import ground truth, and that only `evaluation` may, is exactly right for a research project, and it is enforced by a test. Keep. See 4.7 for a gap in how deep the enforcement goes.
4. **Separating data-quality faults from system anomalies** in the simulator's labels (ADR-0002). Good: it makes ingestion evaluable and prevents conflating "sensor lied" with "system changed".
5. **ADR practice and the research-integrity rules** (`docs/research/README.md`). Falsifiable hypotheses, baselines, seed + scenario hash + model version, negative results recorded. This matches your prompt closely. Keep.
6. **Honest event semantics** (ADR-0003). It states at-most-once, in-process, post-commit delivery, refuses to claim exactly-once, and names an outbox as the upgrade path. It correctly avoids conflating event-driven design with event sourcing. Keep the stance (the scope is questioned in 4.5).
7. **Domain purity rule and frozen-dataclass style** (ADR-0004), UTC-only aware timestamps, injected `Clock`. Sound and cheap. Keep.
8. **Settings hygiene** [Verified by tests]: secrets are `SecretStr`, validation errors do not echo the URL, settings are frozen, integration tests refuse a database not ending in `_test`. Small but careful. Keep.
9. **Tooling strictness**: mypy strict, ruff with a meaningful rule set, `py.typed`, a `src/` layout. Keep.
10. **Restraint about dependencies and infrastructure**: no Kafka, no Kubernetes, no microservices, pandas and scikit-learn deliberately deferred. This matches your principles.

## 4. What is technically weak or incorrectly designed

### 4.1 The plan builds the product before the science [Judgement, high confidence]

Milestone 1 is Device management, Data ingestion with unit conversion and deduplication, Simulation, REST APIs, Alembic migrations and a Postgres telemetry store. Nothing in it can answer "does any learning mechanism work?". Intelligence, Temporal and Prediction are "later".

Risk: months of plumbing that encodes IoT assumptions, then research that has to fit it. Your master prompt asks for the opposite order. The research question needs a simulator and an in-memory experiment harness first. A database is not required to answer it.

### 4.2 Domain vocabulary leaks into what is supposed to be the universal core [Judgement, high confidence]

The README says the core is domain-independent and that smart-city, automotive and IT are "profiles". But the core's own vocabulary is IoT-specific:

- "Device", `DeviceType`, "Device management", "telemetry", `TelemetryNormalized`.
- `MetricDefinition` with a *canonical unit*, *physical bounds* and *expected cadence* (ADR-0004), and ingestion that rejects "physically impossible values" and does "unit conversion".

A Kubernetes service, a road segment, a district, a software release or a vehicle *fleet* is not a device. Application logs and diagnostic trouble codes are discrete events, not unit-bearing scalar metrics with physical bounds. A universal ontology needs something closer to *entity, observation, relationship, event* with a value type that is not assumed to be a physical scalar. "Device" would then be one entity kind among others, supplied by a profile, rather than the foundational aggregate.

This is the single most important design conflict. I am not yet claiming that a universal representation is scientifically viable. That is a Phase 2/3 question, and your prompt rightly says to test it rather than assert it. But the current design assumes the answer is "scalar physical metrics per device".

### 4.3 Relationships are missing from the design [Verified absence, Judgement on importance]

The bounded-context table has no owner for entity relationships or topology. "Event relationships, dependencies" are a late responsibility of `temporal`. There is no concept of a graph, a dependency, an edge, or a time-varying structure anywhere in the milestone-1 design, and the simulator's planned scenarios put "correlated anomalies across devices, multi-variable scenarios" *after* milestone 1.

If TSI's claim is "interconnected" systems, then multivariate coupled behaviour and changing structure must be in the first experiment, not an afterthought. Otherwise the first experiments will be single-signal anomaly detection, where simple methods are hard to beat (next point).

### 4.4 The first experiments planned would sit where the least can be learned [Judgement, partly Verified]

Milestone-1 simulation: a baseline signal with noise and daily seasonality, plus sudden spikes, missing values and data-quality faults. Univariate point anomalies on a seasonal signal are the regime where z-score/EWMA/seasonal-baseline methods are already strong, so an advanced method has little room to show a difference.

Supporting evidence [Verified, external]: Wu & Keogh, *Current Time Series Anomaly Detection Benchmarks are Flawed and are Creating the Illusion of Progress*, IEEE TKDE (2021), DOI 10.1109/TKDE.2021.3112126, arXiv:2009.13807. They argue that many public benchmark problems are solvable by a one-line baseline and that much reported progress may be illusory. I have verified that this paper exists and states those claims; I have not yet done the wider literature survey, so I use it here only as a caution about benchmark design, not as a result about any specific method.

Implication for synthetic design: scenarios must be built so that a simple baseline *cannot* succeed for a known reason (for example, a fault visible only in the relationship between two signals, or a change in coupling with unchanged marginals). Otherwise a positive result proves little.

### 4.5 Event granularity and persistence model are mismatched with research workloads [Judgement, medium confidence]

ADR-0003: each ingested measurement is persisted in a transaction, and a typed Pydantic event is published per accepted measurement (`TelemetryNormalized`) with a nine-field envelope. For research this has two problems:

- **Throughput and reproducibility.** Experiments want millions of points processed as arrays or windows, deterministically, with no database. Per-observation Pydantic events and per-observation transactions would make every experiment slow and couple results to Postgres behaviour.
- **Wrong unit of exchange.** Learning algorithms consume windows/batches/graph snapshots, not single readings. The contract between ingestion and intelligence should probably be a batch or window, with per-observation events as an edge-ingestion detail.

What should survive: the principle "persist in the transaction, publish after commit, events are notifications". What should change: a first-class **in-memory, database-free path** for experiments, and batch-level contracts.

### 4.6 The research core cannot currently run without a database [Verified]

`Settings.database_url` is a *required* field and must start with `postgresql+psycopg://`. Any entry point that builds `Settings` fails without a Postgres URL. A simulator plus detector experiment on a laptop should need no database configuration. Make persistence optional in settings and keep the research path free of it.

### 4.7 Ground-truth isolation is enforced at import level only [Judgement]

The import rules prevent `intelligence` from importing simulation contracts. They do not prevent leakage through:

- **The data itself.** `observation_id` is described as opaque and shared between telemetry and ground truth. If a simulator derives IDs deterministically from the generation sequence, or anomalies change sampling or metadata patterns (for example, missing values only near faults), a model can learn the label from "how the data looks" without importing anything. This needs an explicit leakage test: shuffled IDs, and a check that no metadata field is predictive of labels beyond what a real source would carry.
- **The database.** The ground-truth store is "a separate Postgres schema" in the same database. Nothing separates database roles, so SQL can reach it. Acceptable for now; worth a note, and irrelevant for the in-memory path.
- **Dynamic imports and non-`src` code.** The AST scan only sees static imports under `src/tsi`. Experiments, notebooks and `tests/` are outside it. Experiment code is exactly where leakage tends to happen, so the rule needs to extend to `experiments/`.

### 4.8 The module split into intelligence / temporal / prediction is premature and already shows strain [Judgement, medium-high confidence]

The overview itself admits an unresolved cycle risk between Intelligence and Temporal ("both want windows and features"). That is a symptom. Representation learning, dynamics modelling, change/anomaly detection and forecasting are, in most modern approaches, **one model's different heads or uses**, not independent services: the anomaly score is typically the forecast residual, the change signal is a drift in representation, and uncertainty belongs to the model. Splitting them into modules that talk through events invites duplicated windowing and artificial seams before we know where the real seams are.

I am not saying "merge everything into one blob". I am saying the seams should be derived from the chosen mechanism (Phase 3), not pre-allocated from generic names. Until then, a single research-core module is the lower-risk shape, with ports for data source, model, and evaluator. This also matches your principle "avoid unnecessary abstractions".

### 4.9 Dependencies installed ahead of need [Verified, Judgement on impact]

Runtime dependencies include `fastapi`, `uvicorn`, `alembic`, `sqlalchemy` and `psycopg[binary]`, yet the only code using them is one integration test (SQLAlchemy + psycopg). There is no API and no migration. ADR-0005 defers pandas and scikit-learn "until needed" but does not apply the same rule to the web and DB stack. Low severity, but it contradicts your instruction to select dependencies based on actual requirements. Move to optional dependency groups until the first use.

### 4.10 Packaging and workflow versus the `uv` requirement [Verified]

- No `uv.lock`: no reproducible dependency locking, which your prompt makes mandatory for reproducible experiments and which the project's own ADR-0004 determinism claim ("pinned library versions") depends on.
- Dev tools declared under `[project.optional-dependencies]` rather than `[dependency-groups]`, so they are published as an installable "extra" of the package.
- `scripts/setup.ps1`, `check.ps1` use `python -m venv`, `pip install -e`, and call `.venv\Scripts\*.exe` directly. README and ADR-0005 document pip.
- ADR-0005 explicitly decides "venv and pip". That decision must be superseded by a new ADR, not silently edited.
- `requires-python >=3.12` is fine. Compatibility of future heavy dependencies (for example PyTorch) with the chosen minor version should be verified at the time they are added.

### 4.11 Smaller issues [Judgement, low severity]

- **Contracts cannot reference other modules' contracts.** The rules forbid `contracts` → other module's `contracts` (it fails with "layer-direction"). That avoids coupling, but means a shared identifier or value type must live in the shared kernel, which then grows. Decide deliberately which identifiers live in `shared.domain`.
- **A tautological architecture test.** `test_only_evaluation_may_depend_on_simulation` re-checks the dependency dictionary against itself. It guards edits to the table, which is fine, but it is not evidence about the code. The import scan is what protects the boundary.
- **import-linter covers only the shared kernel today.** Module-level contracts are enforced by the custom AST tests, not import-linter. Two overlapping mechanisms is acceptable now; decide later which one is authoritative so rules are not duplicated and drift apart.
- **No coverage measurement** and no CI configuration in the archive. Quality gates exist as local scripts only.
- **Windows-only scripts.** Fine if the team is on Windows (it appears so); but `uv run` tasks make them portable and thinner.
- **`.gitignore`** lacks `uv.lock` handling decisions (it should be committed), `.vscode`/IDE files, `data/` and experiment output directories.
- **Experiment layout is unspecified**: `experiments/README.md` has no structure for configs, results, or run manifests.

## 5. What is missing

Relative to your master prompt:

| Missing | Why it matters |
|---|---|
| Any intelligence mechanism, baseline or model | No research content exists yet. |
| Entity/relationship/graph representation | Central to "interconnected systems" (4.3). |
| A universal data model that is not IoT-shaped | See 4.2; this must be tested on three domains. |
| Scenario catalogue with *ground-truth structure* (not just anomaly labels) | To evaluate relationship/causal discovery you must know the true dependency graph and when it changes. |
| Evaluation protocol and benchmark strategy docs | Required deliverables; absent. |
| Uncertainty and calibration design | A requirement in your list; nothing in the design. |
| Explanation contract | `AnomalyDetected` reserves an "explanation" field but there is no model for it. |
| Reproducibility infrastructure: run manifests, config hashing as code, golden-hash tests | Specified in ADR-0004, not built. |
| Literature review, novelty assessment, bibliography | All required deliverables; Phase 2. |
| Licence decision | Not yet addressed. |
| CI | Local scripts only. |
| `uv` workflow and lockfile | See 4.10. |

## 6. Recommendations by category

These are **proposals, not changes**. Nothing has been applied.

### 6.1 Keep unchanged

Architecture-test engine and self-checks; `MODULE_DEPENDENCIES` mechanism; ADRs 0001-0004 as historical records; research-integrity rules; settings and logging code; strict typing and lint configuration; no-microservices, no-broker stance.

### 6.2 Refactor

- **Settings:** make `database_url` optional so research and simulation entry points run without Postgres.
- **Packaging:** move to `uv` (`[dependency-groups]` for dev, commit `uv.lock`, `uv run` for every command); thin the PowerShell scripts into `uv run` wrappers. Record it in a new ADR that supersedes the pip decision in ADR-0005.
- **Dependencies:** move FastAPI, uvicorn, Alembic, SQLAlchemy and psycopg into optional groups until their first real use.
- **Architecture tests:** extend the scan to `experiments/`; add a data-leakage test pattern for simulator output (4.7).

### 6.3 Remove or collapse

- The pre-allocated `intelligence`, `temporal`, `prediction` README stubs, replaced by a single research-core module once Phase 3 defines the mechanism (the stubs are just READMEs, so removal is trivial and loses nothing).
- The three-way split `intelligence`/`temporal`/`prediction` in `MODULE_DEPENDENCIES` and in the overview's tables, for the reasons in 4.8.

### 6.4 Redesign (after Phase 3, not before)

- **The core vocabulary and data model** (4.2, 4.3): from Device/Telemetry/Metric to something like entity/observation/relationship/event, validated against three domains. Device-management and unit-conversion functionality becomes a *profile or adapter*, if needed at all.
- **The unit of exchange** between data source and learning: batches/windows, with a database-free in-memory implementation as the default research path (4.5).
- **Milestone 1:** reorder so the first deliverable is *simulator with ground-truth structure + baseline detectors + evaluation harness*, in memory, reproducible, with `uv`. Ingestion, device management and APIs move behind the first working experiment.

### 6.5 Postpone

REST API, Alembic migrations, Postgres persistence of telemetry, `DeviceType` catalogue management, durable messaging, transactional outbox, TimescaleDB, any UI, any deep-learning dependency until a baseline shows a need.

## 7. Alignment with the proposed scientific direction

Your prompt asks whether the implementation supports the intended research direction. [Judgement]

| Required capability | Supported by current foundation? |
|---|---|
| Deterministic synthetic simulation with fault injection | Planned, not built; the design (seed per entity, scenario hash) is sound |
| Ground truth separated from inputs | Yes in principle (import-level); see 4.7 |
| Multi-entity relationships and structural change | **No**; absent from the design |
| Non-scalar observations (logs, DTCs, events) | **No**; the metric model assumes unit-bearing scalars |
| Baselines and benchmark harness | Not started; rules exist |
| Uncertainty, calibration, explanation | Not designed |
| Online adaptation / drift | Not designed (only drift *scenarios* are listed for later) |
| Reproducibility via lockfile | **No**; no lockfile, no `uv` |
| Domain independence | Claimed, but contradicted by IoT vocabulary in the core |

## 8. Compatibility with your documentation structure

Your prompt proposes `docs/decisions/ADR-001-…`. The repository already uses `NNNN-title.md` (ADR-0001 to 0005) and a single `docs/architecture/overview.md`. Following your instruction to adapt to an established convention, I propose:

- Keep the `NNNN-` ADR naming; continue from 0006. Do not renumber. Map your suggested topics onto new ADRs: technology definition (0006), core architecture (0007), data model (0008), event architecture (supersedes or amends 0003, to be decided), research implementation strategy (0009), `uv` migration (supersedes the pip part of 0005).
- Keep `overview.md` as the map and add the other documents from your list (`system_overview`, `bounded_contexts`, `module_dependencies`, `data_flow`, `event_catalogue`) only when they carry real content. Do not create empty files.
- Create `docs/research/` and `docs/experiments/` deliverables during Phases 2 and 5.

## 9. What this audit does *not* cover

- **Literature and novelty.** I have deliberately not drawn scientific conclusions about TSI's novelty or mechanism. Your rules require verified sources and I have verified only one paper so far (cited in 4.4). Findings that depend on research (for example, whether representation, forecast and anomaly score should share one model) are marked as judgement or hypothesis and must be confirmed in Phase 2.
- **The PostgreSQL integration test**, because Docker was not available in my environment.
- **Windows behaviour of the PowerShell scripts.** I read them but could not run them. They look correct.

## 10. Suggested next steps (for your approval)

1. Approve Phase 2 (literature research and novelty assessment), which will also answer the open questions flagged above.
2. In parallel, and only if you want it before Phase 2: apply the small, non-controversial `uv` migration (6.2). It touches packaging only, not architecture.
3. Hold all redesign of the data model, modules and milestone ordering until Phase 3 has defined the mechanism.
