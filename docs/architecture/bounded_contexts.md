# Bounded contexts (proposed, ADR-0011)

Status: proposal for review, 2026-11-14. Nothing implemented.

## Shared vocabulary (shared kernel, `tsi.shared.domain`)
`Entity(id, kind)`, `Channel(id, owner, value_type, role, metadata)`, `Observation`,
`ObservationBatch` (array-based, read-only arrays, UTC time), `Relation(src, dst, kind, directed,
validity, origin)`, `Window`. Defined in ADR-0008. Immutable, no behaviour beyond validation, no
dependency on any module. Growth needs an ADR amendment.

## `simulation`
- **Purpose.** Produce reproducible synthetic systems with known structure for experiments.
- **Language.** Scenario, coupling graph, regime, fault, outage, seasonality, ground truth.
- **Owns.** Scenario specification, generators (coupled dynamics, context, drift, spikes, sensor
  failures, communication outages, missingness), seed handling, ground-truth record.
- **Public contracts.** `ScenarioSpec`; `ObservationRun` (entities, channels, optional declared
  topology and a label-free `ObservationBatch`) through `ScenarioGenerator`. **Private contract**
  `ground_truth` (`GroundTruth`, `GroundTruthProvider`): true relations, relation faults, value
  anomalies; importable only by `evaluation`. Implemented as in ADR-0012. `ScenarioGenerated` event
  not yet implemented.
- **Depends on.** Nothing (shared vocabulary only).
- **Must not.** Know detectors; leak ground truth into the observation stream.
- **Reuse note.** Published generators with ground-truth graphs (CausalTime and others, see
  `docs/research/stage_2b_report.md`) are inspected before writing new ones; licences first.

## `detection`
- **Purpose.** Turn observation batches into calibrated, localised relation-change alarms.
- **Language.** Window, expectation, relation statistic, context, score, calibrated alarm.
- **Owns.** Windowing, baselines (M0 marginal, M1 correlation change, M2 static predictive
  dependence), candidate M3 (context-conditioned relations), online calibration, explanation
  assembly. Packages `baselines/` and `candidates/` (ADR-0009).
- **Public contracts.** `DetectorConfig`, `Detector` port, `Alarm` (relation or channel, time, score,
  calibrated level, context in force), `AlarmRaised` event.
- **Depends on.** Nothing. In particular not on `simulation`, so it cannot see ground truth.
- **Must not.** Use future data in a window; require a database; contain domain-specific logic.

## `evaluation`
- **Purpose.** Decide, reproducibly, whether a detector is better, equal or worse.
- **Language.** Metric, protocol, run, manifest, hypothesis, pass criterion.
- **Owns.** Metrics (detection delay, false alarms per regime change, relation localisation,
  calibration error, robustness to missingness, cost), runner, manifests, leakage checks (shuffled
  identifiers, metadata predictiveness), baseline-triviality check.
- **Public contracts.** `ExperimentSpec`, `RunManifest`, `ExperimentRunCompleted` event.
- **Depends on.** `simulation` and `detection` contracts. The only module allowed to read ground truth.

## `profiles`
- **Purpose.** Carry everything domain-specific, so the core stays domain-free.
- **Language.** Channel declaration, context designation, declared topology, validator, adapter.
- **Owns.** One profile per domain: smart city, automotive, IT infrastructure (and a generic profile
  for tests). Supplies scenario fragments, detector settings, optional unit conversion and bounds,
  log-template or DTC adapters for real sources.
- **Depends on.** `simulation` and `detection` contracts (to build their specifications).
- **Who may depend on it.** Only `bootstrap` and `experiments/`. No core module imports a profile.
- **Must not.** Contain algorithmic logic; modify core behaviour.

## Outside the modules
- `bootstrap/`: composition root (settings, wiring). Persistence is optional there (audit 4.6).
- `experiments/`: run configurations, pre-registered protocols, manifests, notebooks (ADR-0009).
- Not built now: persistence, REST API, durable messaging, UI.

## Why the original device and ingestion modules are gone
Their responsibilities (naming things, unit conversion, rejecting impossible values) are
domain-specific. They become profile adapters, which is where the owner's observation that "device
is too specific" leads. A persistent ingestion service can return later as a separate module with
its own ADR if a real data source requires it.
