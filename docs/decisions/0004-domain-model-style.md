# ADR-0004: Domain model style and domain independence

Status: accepted (2026-11-14)

## Decision
- Domain layers use frozen standard-library dataclasses with invariants enforced in constructors.
  Pydantic is used at the edges: integration-event contracts, API schemas and settings. Domain
  layers may not import Pydantic, SQLAlchemy, FastAPI or structlog (enforced).
- `DeviceType` is data, not code: a named type with `MetricDefinition`s (name, quantity kind,
  canonical unit, physical bounds, expected cadence). Smart-city, automotive and IT profiles are
  catalogue entries, never subclasses or enum members.
- Ingestion rejects only structurally or physically impossible values. Unusual but possible values
  pass through; detecting them is the intelligence module's job.
- Time: all timestamps are UTC and timezone-aware; a `Clock` port is injected; `measured_at` is
  source time and `received_at` is stamped by ingestion. Late, future and out-of-order policies are
  explicit and configurable.
- Determinism: one NumPy `SeedSequence` child per simulated device; scenario config is hashed and
  stored with each run. Reproducibility is guaranteed for pinned library versions and platform, and
  checked with golden-hash tests.

## Consequences
Some mapping code between domain and edges, in exchange for a domain that survives library choices
and keeps domain validation separate from wire validation.
