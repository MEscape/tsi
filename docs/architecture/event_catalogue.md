# Event catalogue (proposed, ADR-0010)

Status: proposal for review, 2026-11-14. Events are immutable, versioned, typed contracts in the
publishing module's `contracts/` package. They use the envelope of ADR-0003 (`event_id`,
`event_type`, `schema_version`, `occurred_at` UTC, `source`, `correlation_id`, `causation_id`,
`payload`). Delivery: in-process, synchronous, at-most-once per handler, failures isolated and
logged, no retries. No module's correctness depends on receiving one.

| Event | Published by | Payload (summary) | Consumers | Notes |
|---|---|---|---|---|
| `ScenarioGenerated` | `simulation` | scenario hash, seed, duration, entity and channel counts; **no ground truth** | `evaluation`, logging | Ground truth is delivered by port to `evaluation`, never in an event |
| `ObservationBatchPublished` | source adapter or `simulation` | batch id, time span, channel count, optional reference | logging, later monitoring | The batch itself travels through the `ObservationSource` port, not the event |
| `AlarmRaised` | `detection` | relation or channel id, time, score, calibrated level, context in force, detector id | `evaluation`, logging | The primary output of the system |
| `ExperimentRunCompleted` | `evaluation` | run id, manifest reference, metric summary | logging, report generation | Carries a reference, not the full manifest |

## Not events (by decision)
- Individual observations: far too fine; batches are values.
- Ground truth: private to `evaluation`.
- Model or baseline state updates: internal to `detection`.

## Versioning
`schema_version` is an integer per event type. Breaking changes publish a new `event_type` version;
consumers in this repository are updated in the same change, since there are no external consumers yet.
