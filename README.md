# TSI: Temporal Systems Intelligence

TSI is an **experimental open research framework** for relation-aware change detection in
monitored systems. It provides a domain-independent observation model, a leak-free simulation and
evaluation harness, baseline and candidate detectors, and online calibration, so that hypotheses
about changes in the relationships between entities can be tested reproducibly. Smart-city IoT,
automotive diagnostics and IT infrastructure monitoring are meant to be *profiles* on top of the
core, not forks of it.

TSI makes **no novelty claim**. A literature review found verified prior art for each of its
capabilities (`docs/research/`). Universality across domains is a hypothesis to be tested, not a
property (ADR-0007). It is not an LLM wrapper, chatbot or RAG application.

**Status:** foundation audit and literature research done; technology definition accepted
(ADR-0007); data model, module structure and event scope accepted (ADR-0008 to ADR-0011);
simulator scenarios S0, S1, S1b, S2 (with gradual transitions), S3a, S3b, S4, S5, S6 and
calibration scenarios C0/C1 (ADR-0012, ADR-0013) implemented; baselines M0, M1, M2, M2r, VARX,
candidate M3 (ADR-0014), online ACI calibration, domain profiles (`generic`, `smart-city`,
`automotive`, `it-infra`), exact threshold calibration & evaluation runner (Protocol v1.0 + A6),
and experiments E0/E0b/E1, E2, and E3–E5 implemented. Earlier plans in
`docs/architecture/overview.md` are superseded in part.

See [`BACKLOG.md`](BACKLOG.md) for the prioritised list of open work.

## Windows setup

Prerequisites:

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (manages Python, the virtual environment and `uv.lock`; it installs Python 3.12 itself if missing)
- Git
- Docker Desktop with the WSL 2 backend (only needed for PostgreSQL and integration tests)
- PowerShell 5.1 or newer

From a PowerShell prompt in the repository root:

```powershell
.\scripts\setup.ps1          # uv sync (creates .venv from uv.lock) and creates .env
.\scripts\db.ps1 up          # starts PostgreSQL 16 in Docker (creates tsi and tsi_test databases)
.\scripts\check.ps1          # ruff, mypy, import-linter, unit + architecture tests
.\scripts\check.ps1 -Integration   # the same, plus integration tests (needs the database)
```

If PowerShell refuses to run the scripts, run them once with
`powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1`, or allow local scripts for your
user with `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Run any tool through uv, for example `uv run pytest`; no manual environment activation is needed.
Add optional capabilities with `uv sync --group api` or `uv sync --group migrations`.

| Command | Purpose |
|---|---|
| `.\scripts\db.ps1 up` / `down` | Start or stop PostgreSQL (data is kept) |
| `.\scripts\db.ps1 reset` | Delete the data volume and start fresh (re-runs the init script) |
| `.\scripts\db.ps1 logs` | Follow the database logs |
| `uv run pytest` | Unit and architecture tests (integration tests are excluded by default) |
| `uv run pytest -m integration` | Integration tests only |
| `uv run ruff check . ; uv run ruff format .` | Lint and format |
| `uv run mypy` | Strict type checking |
| `uv run lint-imports` | import-linter contracts |

## Configuration

All configuration comes from environment variables prefixed `TSI_` (a `.env` file is read in
development). See `.env.example`. Integration tests use `TSI_TEST_DATABASE_URL`, which defaults to
the `tsi_test` database and is refused unless its name ends in `_test`.

## Layout

```
src/tsi/
  bootstrap/   composition root: settings, wiring
  shared/      small shared kernel (domain / application / infrastructure)
  modules/     bounded contexts; they interact only through each other's contracts/
tests/         unit/, integration/, architecture/
docs/          architecture/, decisions/ (ADRs), research/
```

Read `docs/architecture/overview.md` first, then the ADRs in `docs/decisions/`.

## Research integrity

TSI aims to investigate genuinely new learning mechanisms for temporal system intelligence.
Combining existing technologies is not novelty. Every proposed innovation must be compared against
established baselines and validated through reproducible experiments before it is claimed as new.
See `docs/research/README.md`.
