# ADR-0002: Module boundaries, contracts and ground-truth isolation

Status: accepted (2026-11-14). Partly superseded by ADR-0011: the module list is replaced, and `profiles` may also depend on simulation contracts while ground truth stays private to `evaluation`. The mechanism stands.

## Context
Modules must not reach into each other's repositories or models, and simulation ground-truth labels
must never leak into the intelligence side, or evaluation results become meaningless.

## Decision
- Each module has a `contracts/` package (integration events, DTOs, query Protocols). It is the only
  part of a module other modules may import.
- Allowed module dependencies are an explicit, acyclic graph (`MODULE_DEPENDENCIES`). Only
  `application` and `infrastructure` layers may use another module's contracts.
- Ingestion learns about devices through a `DeviceDirectory` query port whose adapter calls device
  management's public interface. An event-fed local projection is a later option.
- Simulation emits two outputs: telemetry (public contract, no labels) and ground truth (separate
  Postgres schema behind a port). They are joined by an opaque `observation_id`, which real sources
  also need for idempotency. Only `evaluation` may depend on `simulation`.
- Simulation labels data-quality faults separately from system anomalies, so ingestion is evaluable too.
- Enforcement: architecture tests (`tests/architecture`, self-checked against synthetic trees) plus
  import-linter contracts. New modules must be registered in the graph.

## Consequences
Boundary violations fail the build. Cross-module features need a deliberate contract and, if the
graph changes, a deliberate edit with a recorded reason.
