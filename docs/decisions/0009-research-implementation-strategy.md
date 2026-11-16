# ADR-0009: Research implementation strategy

Status: **accepted** (2026-11-14). Rules 1 and 3 are enforced by architecture tests.

## Context
Brief section 13/14: keep experimental research code apart from production code, core algorithms
independently testable, reproducible experiments before demonstrations, baselines before
sophistication, negative results recorded. ADR-0007 sets the research questions and the stop rule.

## Decision
1. **Two tiers inside `detection`.** `baselines/` holds established methods (M0 to M2) that we
   maintain and test like production. `candidates/` holds experimental methods (M3 and later) that
   may change freely. Only the composition root and `experiments/` may import `candidates/`; this is
   enforced by an architecture rule. Promotion from `candidates/` needs a recorded experiment result.
2. **Algorithms are pure and database-free.** They take arrays and return arrays or small value
   objects, and run without Postgres, network or global state. The batch path is the default;
   a streaming path reuses the same code with causal windows only (no future data).
3. **`experiments/` is outside `src/`.** It contains run configurations, pre-registered protocols,
   result manifests and optional notebooks. It is composition code: it may import module contracts and
   `evaluation`, never module internals and never ground-truth contracts directly.
4. **Every run writes a manifest:** scenario hash, seeds, detector configuration hash, library lock
   hash (`uv.lock`), code revision, metrics, and the pre-registered protocol identifier.
5. **Pre-registration.** Pass and fail thresholds for each hypothesis are written into
   `docs/experiments/evaluation_protocol.md` and committed before the experiment runs. Changing them
   afterwards requires a dated amendment with a reason.
6. **Baselines first.** M0, M1, M2 must exist and be tested before M3 is implemented. No deep
   learning dependency is added until a baseline comparison shows a need.
7. **Reuse before writing.** Before implementing a comparator, check whether a maintained,
   permissively licensed implementation exists (licence verified first); wrap it behind the
   `Detector` port.
8. **Determinism.** Seeds are derived per entity and channel stream from one master seed, so adding a
   channel does not change the data of others. Golden-hash tests guard this (experiment E0).
9. **Negative results** go to `docs/research/` with the same template as positive ones.

## Consequences
Research stays fast to change without weakening the tested core; leakage and cherry-picking are
structurally harder. The cost is discipline (manifests, protocols) that a small team must keep.
