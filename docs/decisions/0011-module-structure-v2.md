# ADR-0011: Module structure v2

Status: **accepted** (2026-11-14); implemented as skeleton packages and architecture rules. Replaces the module list of ADR-0002 and
`architecture/overview.md` once accepted. The boundary *mechanism* of ADR-0002 (contracts-only
imports, explicit acyclic graph, architecture tests with self-checks, ground-truth isolation) is
kept unchanged.

## Context
The audit (4.1, 4.2, 4.8) found a plan built around an IoT product pipeline (device management,
ingestion, intelligence, temporal, prediction) with a cycle risk the plan itself admits, and no home
for relations. ADR-0007 narrows the project to a research framework with one candidate method and
an evaluation harness. Modules should follow that purpose, not generic names.

## Decision
Four bounded contexts plus a small shared vocabulary. Details in `architecture/bounded_contexts.md`
and `architecture/module_dependencies.md`.

| Module | Purpose | May depend on (contracts only) |
|---|---|---|
| `simulation` | Seeded generation of coupled systems with context, regimes, faults, missingness; emits observation batches and, separately, ground truth | none |
| `detection` | Windowing, baselines M0 to M2, candidate M3, online calibration, explanations; emits alarms | none |
| `evaluation` | Metrics, experiment runs, manifests, leakage checks | `simulation`, `detection` |
| `profiles` | Domain configuration and adapters (city, automotive, IT): channel declarations, context designation, declared topology, validators, source adapters | `simulation`, `detection` |

- **Vocabulary** (`Entity`, `Channel`, `ObservationBatch`, `Relation` and their enums; `Window` is deferred, see ADR-0008) lives
  in `tsi.shared.domain` as a small, reviewed shared kernel (ADR-0008). Adding a type to it needs an ADR
  amendment, because a growing shared kernel is how boundaries erode.
- **`detection` is one module** instead of intelligence, temporal and prediction: representation,
  expectation, relation scoring and calibration are tightly coupled stages of one pipeline
  (audit 4.8). Internal seams are packages inside the module.
- **Nothing depends on `profiles` except the composition root (`bootstrap`) and `experiments/`.**
  The core stays domain-free (ADR-0007, brief section 11).
- **Ground-truth isolation is structural:** only `evaluation` depends on `simulation`, so `detection`
  cannot import ground truth; the rule is already enforceable by the existing graph test.
- **Removed from the plan:** `device_management` and `data_ingestion` as modules. Their useful parts
  become profile adapters. **Postponed:** persistence, API, durable messaging (audit 6.5).

## Alternatives considered
- Keep the original seven modules: rejected, see Context.
- One single module: rejected; the ground-truth boundary between `simulation`/`evaluation` and
  `detection` is the one split with a hard scientific reason, and `profiles` must stay outside the core.
- Vocabulary as its own module with contracts: rejected for now, because every module would need a
  contract import for basic types, and cross-module contract imports are forbidden by design. The
  shared kernel is the DDD-recognised fit for a small, stable ubiquitous language.

## Consequences
Smaller graph (four nodes, two edges per dependent). The Phase 4 implementation changes are listed in
`architecture/module_dependencies.md` and need your approval before any code is touched.
