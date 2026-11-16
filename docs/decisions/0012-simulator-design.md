# ADR-0012: Simulator design for scenarios S0 and S1

Status: accepted (2026-11-15). Covers the first simulator increment; later scenarios extend it
through new ADRs or amendments.

## Context
Experiments E0 to E2 need synthetic systems with known structure, reproducible bit for bit, whose
ground truth the detector side cannot reach (ADR-0002, ADR-0009, evaluation protocol).

## Decision
1. **Model.** Latent state `x[t] = phi * x[t-1] + sqrt(1 - phi^2) * eps[t]`, `eps[t] ~ N(0, R(t))`
   with `R(t)` a correlation matrix (unit diagonal), piecewise constant in time. Observed values are
   `mean + scale * (x + seasonal)` plus injected anomalies.
   Because `R` has a unit diagonal, **every channel keeps a standard-normal marginal whatever the
   coupling is**. A change of a relation therefore alters the correlation structure only. This is
   exactly the property scenario S1 needs, and it is tested (std ratio within 0.8 to 1.25, mean
   shift below 0.4 standard deviations, correlation 0.8 before and about 0 after, over three seeds).
2. **Seeds.** One master seed spawns one stream per entity (noise, phase, mean, scale in a fixed
   order). The series of an entity does not depend on how many entities exist; a test pins this. An
   earlier draft drew scales from a shared stream, which would have broken that property.
3. **Ground truth is separate.** `ScenarioGenerator.generate` returns an `ObservationRun` with no
   truth by construction (a test pins its field list). `GroundTruthProvider.ground_truth(spec)` is a
   second entry point in `contracts/ground_truth.py`, which only `evaluation` may import
   (rule `ground-truth-isolation`). Ground truth is a pure function of the spec, so no object that
   carries observations ever carries labels.
4. **Layers.** Pure numerical code in `domain/generator.py` (NumPy only, no Pydantic);
   specification and truth models in `contracts/` (Pydantic, frozen, extra fields forbidden);
   translation, hashing and the use cases in `application/`.
5. **Identity.** `scenario_hash` is the SHA-256 of the canonical JSON of the specification.
   Golden hashes of the value arrays (rounded to six decimals) for S0 and S1 at seed 1 are pinned
   against the versions in `uv.lock`; if a lock update changes them, find out why before updating.
6. **Anomaly consistency.** Injected anomalies equal the difference to a clean twin run (same seed,
   anomalies removed) and coincide exactly with the ground truth (tested).

## Known limitations (they bound what results may claim)
- A "relation" is a **contemporaneous correlation** between two channels. It has no direction, no
  lag structure of its own and no causal meaning. Results say nothing about causal discovery.
  **Correction (2026-11-15):** this ADR first said lag-based detectors would see the coupling
  "indirectly". That was wrong. Conditioned on its own past, a channel's lagged dependence on its
  partner is zero both before and after a change of `rho`, so a detector built on lagged
  coefficients (M2) has nothing to see. Measured: M2 finds 0 of 60 changes, while a detector on the
  residual correlation of the same model (M2r) finds 59 of 60 (`docs/experiments/results_e0_e1.md`).
  Any claim about Granger-style or GCAD-like methods needs a scenario with genuinely lagged coupling
  (proposed as S1b); S1 cannot support it.
- Gaussian, linear, stationary marginals, one shared autocorrelation, regular sampling.
- No context channels, regime scenarios (S2, S3), drift (S4), observation-process faults (S5) or
  missingness (S6) yet. Hypothesis RQ1 cannot be tested until S2 exists.
- Relation changes are abrupt and permanent (end of run); gradual drift is S4.
- Only pairs of entities are coupled in the factories; richer graphs need a new factory.

## Consequences
(Updated 2026-11-15.) S0 and S1, and the E0 checks that need no detector (determinism, seed independence, label-free
output, truth consistency) are in place, and the detector-dependent checks have been run with the
baselines M0, M1, M2 and M2r through the evaluation runner (identifier invariance, structural
metadata check, E0b). The classifier-based metadata test waits for scenarios with missingness.
