# ADR-0006: uv as the Python project and dependency manager

Status: accepted (2026-11-14). Supersedes the "venv and pip" bullet and the dependency list of
ADR-0005. All other ADR-0005 decisions stand.

## Context
The foundation audit (`docs/architecture/foundation_audit.md`, 4.9 and 4.10) found no lockfile, pip
and venv in all scripts, dev tools published as an installable extra, and web/migration libraries
installed although no code used them. Reproducible experiments need pinned, locked dependencies.
The owner made `uv` mandatory.

## Decision
- `uv` manages Python version (`.python-version` = 3.12), environment (`.venv`) and `uv.lock`.
  `uv.lock` is committed.
- Dependencies are split (PEP 735 groups, `[dependency-groups]`):
  - runtime core: numpy, pydantic, pydantic-settings, structlog
  - `dev` (default): import-linter, mypy, pytest, ruff
  - `db` (default): sqlalchemy, psycopg (used by the integration test; needed so mypy resolves tests)
  - `migrations` (opt-in): alembic. Unused until a migration exists.
  - `api` (opt-in): fastapi, uvicorn, httpx. Unused until an API layer exists.
- Commands run through `uv run --locked ...`; the scripts `setup.ps1` and `check.ps1` are thin
  wrappers. `--locked` fails when `uv.lock` is out of date with `pyproject.toml`.
- Build backend stays setuptools with a `src` layout. Switching backend is not needed for this
  decision and is not evaluated here.
- pip and Poetry are not part of the workflow.

## Verification (2026-11-14, Linux sandbox, clean copy)
`uv lock` resolved 46 packages; `uv sync --locked` plus ruff, ruff format, mypy (strict),
import-linter and pytest all passed (43 passed, 1 integration test deselected). `fastapi`, `alembic`,
`uvicorn` and `httpx` are not installed by default.
Not verified: the PowerShell scripts were not executed (no Windows host); the PostgreSQL
integration test was not run (no Docker).

## Consequences
- Contributors install `uv` once; it also fetches Python 3.12 when missing.
- Moving the unused libraries out of the runtime core shrinks the default install and keeps the
  dependency list honest. Re-adding them is a one-line `uv sync --group ...`.
- `Settings.database_url` is still required (audit 4.6). That is a code change deferred to the
  architecture redesign, not part of this packaging decision.
- CI, when added, should run `uv sync --locked` followed by the same commands as `check.ps1`.
