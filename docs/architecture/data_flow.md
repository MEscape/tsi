# Data flow (proposed)

Status: proposal for review, 2026-11-14.

## One experiment run (batch mode)

```mermaid
sequenceDiagram
    participant X as experiments/
    participant E as evaluation
    participant P as profiles
    participant S as simulation
    participant D as detection
    X->>E: ExperimentSpec (protocol id, scenario ids, detectors, seeds)
    E->>P: load profile (channel declarations, context, topology)
    E->>S: ScenarioSpec + master seed
    S-->>E: GroundTruth (kept inside evaluation only)
    S-->>D: ObservationBatch stream (no labels, UTC, causal order)
    D-->>E: Alarm stream (relation, time, score, calibrated level, context)
    E->>E: metrics, leakage checks, baseline-triviality check
    E-->>X: RunManifest (hashes, seeds, lock hash, metrics, protocol id)
```

The simulator output reaches `detection` through a port. Ground truth is handed to `evaluation`
only. `evaluation` wires both because only it may depend on `simulation` contracts.

## Inside `detection` (per batch)

1. **Window.** Align channels on a grid (ADR-0008, question 3): numeric channels by mean/last,
   event channels by count, categorical by last value; context channels attached. Only past data
   enters a window.
2. **Expectation.** Baselines predict each channel (M0).
3. **Relation statistic.** Pair statistics per window (M1, M2) and, for the candidate, expected pair
   statistics given context (M3).
4. **Calibrate.** Online adaptation of thresholds toward a target false-alarm rate.
5. **Decide and explain.** Emit `Alarm` for relations over threshold, listing context in force.

## Streaming mode
The same detector code runs on one batch at a time with state carried between calls. No component
reads ahead. The batch path is therefore a loop over the streaming path, so experiments and live
use share one implementation.

## Real data (later)
`profiles` adapters turn a real source (CSV, a metrics API, a CAN log) into `ObservationBatch`.
`detection` and `evaluation` are unchanged; without ground truth only unlabelled metrics apply
(alarm rate, stability), and labelled public datasets use their own label contracts in `evaluation`.

## Reproducibility
One master seed produces per-entity, per-channel child seeds. The manifest records scenario hash,
detector configuration hash, `uv.lock` hash and code revision. A golden-hash test pins the simulator
output for fixed seeds.
