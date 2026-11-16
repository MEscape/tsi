# ADR-0008: Core data model, domain-independent vocabulary

Status: **accepted** (2026-11-14, owner accepted the Phase 4 proposals including the answers below).
Implemented in `tsi.shared.domain.model` with unit tests.

### Implementation notes (2026-11-14)
- An observation is one cell of an `ObservationBatch`; no per-observation class exists, because
  the batch is the unit of exchange.
- `ObservationBatch` is a dense, time-aligned matrix: rows are strictly increasing UTC timestamps
  (`datetime64[ns]`) shared by all channels, columns are channels. Absent readings are cells with
  status `MISSING` and value NaN. Categorical channels hold integer codes, event channels counts.
  Irregular per-channel sampling is handled by an adapter or by the detector's windowing.
- `Channel` belongs to one entity (`entity_id`); `metadata` is a canonical tuple of pairs so the
  type stays hashable.
- `Window` is **not** in the shared kernel yet. It is added when the detection module defines it
  and a second module needs it (amendment to ADR-0011's vocabulary list).

## Context
The foundation audit (4.2, 4.3) found that "Device", "Telemetry" and `MetricDefinition` (with a
mandatory canonical unit, physical bounds and cadence) put an IoT vocabulary into what must be a
domain-independent core. The owner confirmed that "device" is too specific. Relationships between
entities were also missing.

## Proposal
Five concepts. The aim is the smallest set that can express the three test domains.

| Concept | Meaning | Notes |
|---|---|---|
| `Entity(id, kind)` | Anything observed or related: sensor, road segment, ECU, service, container | `kind` is an open string supplied by a profile. The core never branches on it. |
| `Channel(id, entity_kind or entity, value_type, role, metadata)` | A stream an entity produces | `value_type`: numeric, categorical, event. `role`: signal or context. Unit, bounds and expected cadence are **optional metadata**, never required. |
| `Observation(entity_id, channel_id, time, value, status)` | One timestamped value | `time` is timezone-aware UTC. `status` carries only what a real source could report (for example "missing"), never ground truth. Events are observations of an `event` channel. |
| `Relation(src, dst, kind, directed, valid_from, valid_to, origin)` | A link between entities | `origin`: declared (topology known from outside) or estimated. Estimated relations are detector outputs, not inputs. |
| `Context` | Exogenous conditions (load, weather, mode) | **Not a separate type**: it is a `Channel` with `role = context`. This avoids another abstraction. |

Unit of exchange between a data source and a detector: an `ObservationBatch` or a window, array-based
(audit 4.5). Per-observation events are an edge detail, not a core contract.

### Mapping from the existing plan
| Existing | Replaced by |
|---|---|
| `Device` | `Entity(kind="device")` in an IoT profile, one kind among many |
| `DeviceType` | the `kind` string plus the profile's channel declarations |
| `MetricDefinition` | `Channel`; unit, bounds and cadence optional |
| canonical unit conversion, physical-bounds rejection | profile adapters or validators outside the core |
| `TelemetryNormalized` | `ObservationBatch` |

### Expressiveness check against the three test domains (design-level, untested)
- Smart city: PM2.5 sensor = `Entity("sensor")` with a numeric channel; "road segment adjacent to
  road segment" = declared `Relation`; weather = context channel on a district entity.
- Automotive: diagnostic trouble code = event channel on an ECU entity; battery-to-ECU coupling =
  relation (declared or estimated); ambient temperature = context channel.
- IT: latency, CPU = numeric channels on service/host entities; call graph = declared relations;
  deployment version = categorical context channel; error log line = event after template
  extraction by an adapter (log parsing stays outside the core).

## Open questions and recommended answers (2026-11-14)
Status of the answers: recommendations for owner review; they become part of the decision when the ADR is accepted.
1. **Hierarchy** (a district contains sensors): a `part_of` relation kind; no first-class parent. Keeps
   the model flat.
2. **Vector or multi-valued channels:** separate scalar channels grouped by a `group` metadata
   field. No shape generalisation.
3. **Windows over mixed or irregular channels:** the detector's windowing component aligns channels to
   a regular grid (numeric by mean or last, event by count, categorical by last value); irregular
   sampling is handled by that aggregation. Known loss: sub-window timing. Revisit if experiments show harm.
4. **`status` and label leakage:** `status` is limited to values a real source could report (for
   example `ok` or `missing`), never fault labels; experiment E0 tests that identifiers and metadata
   are not predictive of ground truth.
5. **Profile-specific validation (units, bounds):** lives in `profiles`, applied by adapters before
   observations enter the core.

## Consequences
If accepted, the milestone-1 plan for device management and unit conversion is replaced by a
profile-level adapter. The expressiveness claim remains a hypothesis until experiment E5.
