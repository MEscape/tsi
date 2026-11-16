> **Note (2026-11-14):** this overview predates the foundation audit and the literature research.
> The device/telemetry vocabulary and the module split below are under review; see
> `foundation_audit.md`, ADR-0007 and ADR-0008. It is kept for history until the redesign is approved.

# TSI architecture overview

Approved baseline for milestone 1. Decisions and their rationale are recorded as ADRs in
`docs/decisions/`; this document is the map.

## Bounded contexts

| Context | Owns | Publishes | Depends on (via `contracts` only) | Milestone |
|---|---|---|---|---|
| Device management | `DeviceType` catalogue, `Device` aggregate, status lifecycle | `DeviceRegistered`, `DeviceStatusChanged` | none | 1 |
| Data ingestion | Validation, normalization, unit conversion, deduplication, telemetry store, rejection records | `TelemetryReceived`, `TelemetryNormalized`, `TelemetryRejected` | Device management (directory query) | 1 |
| Simulation | Scenarios, runs, signal generators, fault injection, ground-truth store | `SimulationStarted`, `SimulationCompleted` | Device management (register devices), Data ingestion (submit telemetry) | 1 |
| Intelligence | Baselines, detectors, features, explanations | `AnomalyDetected` | Data ingestion | later |
| Temporal | Windows, aggregation, event relationships, dependencies | none yet | Data ingestion | later |
| Prediction | Forecasters, failure estimates, confidence, accuracy tracking | `PredictionGenerated`, `PredictionValidated` | Data ingestion, Temporal | later |
| Evaluation | Metrics, experiments, model versions, benchmarks | none yet | Simulation ground truth (sole consumer), Intelligence and Prediction events | later |

Prediction pairs each forecast with the *observed* value from ingested telemetry and emits
`PredictionValidated`. Evaluation aggregates those into benchmarks and is the only context allowed
to use ground truth.

Open boundary (not needed for milestone 1): Intelligence and Temporal both want windows and
features. A contract-level cycle appears if Intelligence queries Temporal while Temporal consumes
`AnomalyDetected`. To be settled by ADR before the intelligence milestone.

## Dependency rules

The allowed module graph is `MODULE_DEPENDENCIES` in `tests/architecture/analysis.py`
(single source of truth; edit it deliberately and record why).

Inside a module: `api -> application -> domain` and `infrastructure -> application -> domain`.
`contracts` is the published language and the only thing other modules may import.

Enforced by architecture tests and import-linter (ADR-0002):

- `domain` imports only the shared domain and its own domain, and no DB, web, Pydantic or logging library.
- DB libraries only in `infrastructure`; web frameworks only in `api`.
- Cross-module imports must be `contracts` only, only along an allowed edge, and only from `application` or `infrastructure`.
- Nothing except `bootstrap` and `tsi.api` imports `bootstrap`/`tsi.api`; shared never imports modules.
- Only `evaluation` may depend on `simulation`, so ground truth cannot reach the intelligence side.
- Every module directory must be registered; the module graph must be acyclic.

## Event catalogue

All events listed in the specification are integration events. Domain events stay inside a module.

| Event | Producer | Expected consumers | Notes | Milestone |
|---|---|---|---|---|
| `DeviceRegistered` | Device management | none yet | Device ID, type, metric definitions reference | 1 |
| `DeviceStatusChanged` | Device management | none yet | Old and new status, reason | 1 |
| `TelemetryReceived` | Data ingestion | audit/logging | Accepted for processing, before validation | 1 |
| `TelemetryNormalized` | Data ingestion | test subscriber; later intelligence, temporal, prediction | Canonical unit, `measured_at`, `received_at`, `observation_id` | 1 |
| `TelemetryRejected` | Data ingestion | evaluation later | Reason code: unknown device, inactive device, unknown metric, unit mismatch, invalid timestamp, physically impossible value, duplicate | 1 |
| `SimulationStarted` | Simulation | evaluation later | Run ID, seed, scenario hash | 1 |
| `SimulationCompleted` | Simulation | evaluation later | Status (completed, failed, aborted), counts; never labels | 1 |
| `AnomalyDetected` | Intelligence | evaluation, prediction | Score, explanation, detector and version | reserved |
| `PredictionGenerated` | Prediction | evaluation | Horizon, estimate, interval, model version | reserved |
| `PredictionValidated` | Prediction | evaluation | Prediction vs observed value, error | reserved |

Envelope fields: `event_id`, `event_type`, `schema_version`, `occurred_at` (UTC), `source`,
`correlation_id`, `causation_id`, `payload`.

## Milestone 1 plan

1. Skeleton and tooling (done).
2. Shared kernel and in-process dispatcher, with event-semantics ADR.
3. Device management: domain, persistence, migration, events, API.
4. Data ingestion: contracts, validation, normalization, deduplication, persistence, events, API.
5. Simulation: seeded scenarios, baseline signal with noise and daily seasonality, sudden spikes, missing
   measurements, data-quality faults, separate ground-truth store, run use cases, API.
6. End-to-end acceptance: same seed gives identical telemetry; rejected count equals injected
   data-quality faults; ground truth unreachable from ingestion.

Simulation scenarios still to add after milestone 1: gradual drift, sensor failure, communication
interruptions, correlated anomalies across devices, multi-variable scenarios.
