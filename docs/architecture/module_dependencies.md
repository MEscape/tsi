# Module dependencies and enforcement (proposed)

Status: proposal for review, 2026-11-14. The code changes below are **not applied**.

## Dependency graph

```mermaid
flowchart TD
    subgraph core[tsi.shared.domain - vocabulary]
        V[Entity, Channel, Observation,\nObservationBatch, Relation, Window]
    end
    SIM[simulation]
    DET[detection]
    EVAL[evaluation]
    PROF[profiles]
    BOOT[bootstrap]
    EXP[experiments/]
    SIM --> V
    DET --> V
    EVAL --> V
    PROF --> V
    EVAL -- contracts --> SIM
    EVAL -- contracts --> DET
    PROF -- contracts --> SIM
    PROF -- contracts --> DET
    BOOT --> PROF
    BOOT --> EVAL
    EXP --> EVAL
    EXP --> PROF
```

Arrows mean "imports from, through contracts only" between modules; every module may import the
shared vocabulary. There are no cycles. `detection` and `simulation` do not know each other.

## `MODULE_DEPENDENCIES` (replacement for the current mapping)

```python
MODULE_DEPENDENCIES = {
    "simulation": frozenset(),
    "detection": frozenset(),
    "evaluation": frozenset({"simulation", "detection"}),
    "profiles": frozenset({"simulation", "detection"}),
}
```

## Rules, mapped to tests

| Rule | Source | Status |
|---|---|---|
| Domain layer imports no DB, web, pydantic, structlog | ADR-0004, existing test | exists |
| Modules import other modules only through `contracts` | ADR-0002, existing test | exists |
| Dependency graph is acyclic; all modules registered | existing test | exists, new graph |
| Only `evaluation` depends on `simulation` among core modules | ADR-0002 | exists (`profiles` is the explicit second dependent, see below) |
| Nothing but `bootstrap` and `experiments/` imports `profiles` | ADR-0011 | **new** |
| Only `bootstrap` and `experiments/` import `detection.candidates` | ADR-0009 | **new** |
| `experiments/` imports module contracts and `evaluation` only; never `*.domain`, `*.application`, `*.infrastructure`, never `simulation.contracts.ground_truth` | ADR-0009, audit 4.7 | **new** (scan extended to `experiments/`) |
| `detection` imports no I/O or network libraries in `domain` | ADR-0009 | covered by domain purity, extended list optional |
| Shared vocabulary size guard: public types in `tsi.shared.domain.model` are listed in a test | ADR-0011 | **new**, small |
| Data-leakage: observation batches from the simulator contain no label-bearing field; identifiers shuffled in a control run give the same detector output | ADR-0008, audit 4.7 | **new**, experiment E0 |

Note on `profiles`: ADR-0002 states that only `evaluation` may depend on `simulation`. ADR-0011 adds
`profiles` as a dependent of `simulation` contracts. The ground-truth contract stays private to
`evaluation` (rule on `ground_truth` above), so isolation is preserved. This is an intentional,
recorded edit of the ADR-0002 rule.

## Applied code changes (2026-11-14, after owner approval)

| # | Change | Result |
|---|---|---|
| 1 | New `MODULE_DEPENDENCIES`; rules `ground-truth-isolation`, `experimental-code-isolation`; `profiles` as adapter module; every rule has a negative self-check | 30 synthetic violation cases plus a compliant tree pass |
| 2 | `experiments/` scanned with rule `experiment-boundary`; 6 violation cases and a compliant case | real directory passes (holds no code yet) |
| 3 | `tsi.shared.domain.model`: `Entity`, `Channel`, `Relation`, `ObservationBatch`, enums; size guard test | 31 unit tests |
| 4 | `Settings.database_url` optional, `require_database_url()` for persistence paths | tests updated |
| 5 | Stub READMEs removed; skeleton packages created for the four modules | ruff, mypy, import-linter, pytest all green (97 passed) |
| 6 | `overview.md` carries a pointer note; this document replaces it as the map | done |

### Refinements made while implementing (not in the proposal)
- **`experiments/` import allow-list** is: any module's `contracts`; `evaluation.application`;
  `detection.baselines` and `detection.candidates` (they wire detectors); anything in `profiles`;
  the shared kernel and `bootstrap`. Everything else in a module (`domain`, `application` of other
  modules, `infrastructure`) and the ground-truth contract are forbidden.
- **Rule precedence:** the specific rules (`ground-truth-isolation`, `experimental-code-isolation`)
  are evaluated before the generic ones, so each violation is reported under one clear name.
- **Ground truth:** only `evaluation` and the non-contract parts of `simulation` may import it. The
  `simulation.contracts` package itself must not, which stops a re-export from bypassing the rule.
  The composition root may not read ground truth either.
- **`profiles`** is an adapter module: all its packages may use other modules' contracts, and no
  entry of `MODULE_DEPENDENCIES` may list it (test `test_nothing_depends_on_adapter_modules`).
- **`Window`** is deferred (ADR-0008, implementation notes).

### Not yet done
- The streaming/batch pipeline, simulator and detectors do not exist; the modules are empty packages.
- No continuous integration; the PostgreSQL integration test and the PowerShell scripts were not run here.
