# ADR-0005: Tooling and dependency baseline

Status: accepted (2026-11-14). Partly superseded by ADR-0006 (venv and pip replaced by uv; dependency list revised).

## Decision
- Synchronous stack: SQLAlchemy 2 (sync), psycopg 3, synchronous FastAPI endpoints. Async can be
  introduced later at the edges.
- Runtime dependencies: alembic, fastapi, numpy, psycopg[binary], pydantic, pydantic-settings,
  sqlalchemy, structlog, uvicorn. Dev: httpx, import-linter, mypy (strict), pytest, ruff.
- pandas and scikit-learn are deliberately not installed until the intelligence milestone needs them.
- Units: a small in-house registry for milestone 1; `pint` is reconsidered when needed.
- Plain PostgreSQL for telemetry (time-ordered indexes); TimescaleDB or partitioning is a later,
  separately approved decision.
- One Alembic environment, one Postgres schema per module.
- Windows: Python 3.12 with venv and pip, PowerShell scripts instead of a Makefile, Docker Desktop
  (WSL 2) for PostgreSQL. Integration tests use a compose-managed `tsi_test` database, not
  testcontainers, and refuse to run against any database not named `*_test`.
- setuptools with a `src` layout as the build backend (no extra build dependency).

## Consequences
Minimal moving parts and easy local setup; any significant new infrastructure needs a new ADR.
