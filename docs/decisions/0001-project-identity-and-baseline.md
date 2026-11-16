# ADR-0001: Project identity and architectural baseline

Status: accepted (2026-11-14)

## Context
The project started under the working title IE-CORE and is now named TSI (Temporal Systems
Intelligence). It targets a reusable, domain-independent engine for understanding and predicting
the behaviour of real-world systems, with smart cities, automotive diagnostics and IT monitoring as
later applications.

## Decision
- The project, Python package, distribution and environment prefix are `tsi` / `TSI_`.
- Modular monolith with DDD bounded contexts, Clean Architecture, ports and adapters and explicit
  events. No microservices, message brokers or full event sourcing in the first iterations.
- Python 3.12+, PostgreSQL, SQLAlchemy 2, Alembic, Pydantic v2, FastAPI, Docker Compose.
- Work proceeds one reviewed stage at a time; significant infrastructure or dependency changes are
  proposed before they are introduced.
- Scientific novelty is never claimed from combining existing technology. It requires comparison
  with established baselines and reproducible experiments (see `docs/research/README.md`).

## Consequences
Simple local operation and strong module boundaries now, with a path to durable messaging and
service extraction later if it is ever justified.
