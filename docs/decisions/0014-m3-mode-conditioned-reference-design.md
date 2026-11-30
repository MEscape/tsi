# ADR-0014: Design of M3 (mode-conditioned relation baseline) and reference acquisition

Status: **accepted** (2026-11-30; implements backlog D-02a and protocol amendment A6d).

## Context
A strictly causal streaming detector starting fresh on an evaluation run (`S2`, `S3a`, `S3b`) sees
only mode 0 during its initial prefix (`train_rows = 500`, before the first switch at step >= 800).
In `S3b`, a true relation fault can start 50 to 150 steps after the **first** switch into mode 1.
Without prior clean reference statistics for mode 1, no causal detector can separate a legitimate
change of mode 1's correlation structure (`0.8 -> 0.2`) from an immediate fault (`0.2 -> -0.3`) on
the first visit.

Equally important, simulator seeds draw independent per-channel means (`Uniform(-5, 5)`), scales
(`Uniform(0.5, 2.0)`) and seasonal phases, whereas the **innovation/residual correlation matrix**
`R_m` per operating mode `m` is invariant across seeds.

## Decision
1. **Two-part causal architecture for M3 (`detection/candidates/m3_mode_relation.py`):**
   - **Per-run whitening:** Fit a causal `VAR(1)` model on the evaluation run's own clean initial
     prefix (`train_rows = 500`, matching M2r) to remove per-channel autocorrelation and mean/scale
     differences without importing seed-specific offsets.
   - **Mode-filtered residual buffer with sample-size variance normalization:** Retain `(residual, mode)` pairs in a causal sliding buffer
     of length `window`. Skip boundary pairs where `mode[t] != mode[t - 1]` so switch-step jumps
     never contaminate residual correlations, score only over rows matching the active mode `m`
     (requiring at least `min_rows` complete same-mode rows), and scale the pair deviation by
     `sqrt(n_eff / window)` so shorter post-switch windows (`n_eff < window`) have the same null
     sampling variance as full-length calibration windows.
   - **Per-mode correlation references `R_m`:**
     - *Historical clean reference (default for E2):* Estimate scale-invariant residual correlation
       matrices `R_m` per mode `m` from clean stationary historical runs (`C0`, `C1`) on **fit
       seeds 201 to 205**, strictly disjoint from threshold-calibration seeds (`101 to 110`) and
       evaluation seeds (`1 to 30`). This mirrors multimode process monitoring where each normal
       operating mode is characterised from historical fault-free data before deployment, and
       prevents in-sample threshold optimism.
     - *Online fallback:* For any mode `m` not present in the historical reference table, learn
       `R_m` causally from the first `mode_warmup` complete residuals observed in mode `m` (which
       assumes the first visit to an unseen mode is fault-free).
   - **Ablation hook (`use_context: bool = True`):** When `use_context=False` (RQ1b), M3 ignores
     all context columns and uses a single static mode-0 reference fitted on the run's initial
     prefix, reducing cleanly to M2r.
2. **VARX static comparator (`detection/baselines/m2x_varx.py`, protocol A3):**
   - Fits `x[t] = A x[t-1] + B u[t] + c + e[t]` (exogenous context `u[t]` + intercept) and scores
     deviation of rolling residual correlation against a **single static** reference correlation.
   - When clean historical runs spanning multiple modes (fit seeds `201 to 205`) are supplied,
     per-channel exogenous shift `B` is identified on standardized signals so VARX cancels
     exogenous mean shifts cleanly while remaining static in its correlation reference — testing
     whether exogenous mean control (ODMDwC-style) suffices or whether per-mode correlation
     conditioning (M3) is needed.
3. **No ground-truth leakage:** Both M3 and VARX consume only `ObservationBatch` and `Channel`
   declarations; historical fit runs use fault-free, switch-free `C0`/`C1` runs on disjoint seeds
   (`201 to 205`), never touching `GroundTruth` or evaluation/calibration seeds.
4. **No novelty claim (ADR-0007 amendment):** M3 is a streaming, relation-level, known-mode
   multimode monitor; RQ1 confirms an established principle inside TSI's harness.

## Consequences
- `M3` stays inside `detection/candidates/` (experimental isolation enforced by architecture tests).
- `VARX` joins `detection/baselines/` alongside `M0`, `M1`, `M2`, `M2r`.
- Seed ranges are strictly partitioned: fit (`201..205`), threshold calibration (`101..110`),
  registered evaluation (`1..30`), unit tests (`701+`, `901+`).
