# Target architecture (proposed)

Status: proposal for review, 2026-11-14. Depends on ADR-0007 (definition), ADR-0008 (data model),
ADR-0009 (research strategy), ADR-0010 (events), ADR-0011 (modules). Nothing is implemented.

## 1. Two architectures, kept apart
- **Scientific architecture:** the mechanism being tested: windows, baselines M0 to M2, candidate M3,
  calibration, evaluation (`core_mechanisms.md`). Nothing here is an innovation claim (ADR-0007).
- **Software architecture:** how it is built so that it is testable, replaceable and keeps its
  boundaries. A clean structure does not make the science novel; it makes the experiments trustworthy.

## 2. Shape
Modular monolith in one Python package, one process, no network between modules.

```
src/tsi/
  shared/domain/      vocabulary: Entity, Channel, Observation, ObservationBatch, Relation, Window
  shared/application/ event envelope and in-process dispatcher
  shared/infrastructure/ structured logging
  modules/
    simulation/       contracts/ domain/ application/
    detection/        contracts/ domain/ application/ baselines/ candidates/
    evaluation/       contracts/ domain/ application/
    profiles/         contracts/ city/ automotive/ it_infra/ generic/
  bootstrap/          composition root: settings, wiring
experiments/          run configs, protocols, manifests, notebooks (outside src/)
```

## 3. Principles from your list, and where I deviate
| Preference | Applied | Deviation and reason |
|---|---|---|
| Clean Architecture, ports and adapters | Yes: domain independent of infrastructure; ports for source, detector, alarm sink | Layers inside a module stay light; algorithmic modules are mostly pure functions and classes, not entities with repositories |
| Modular monolith, strong boundaries | Yes, enforced by architecture tests | None |
| DDD, bounded contexts | Bounded contexts and ubiquitous language: yes | Tactical patterns (aggregates, repositories, domain services) are used only where there is behaviour to protect. `simulation` and `detection` are numerical, not rich domains. This avoids ceremony |
| Event-driven architecture | For alarms and run lifecycle | Not for the numerical data path (ADR-0010) |
| Explicit contracts, typed events | Yes | None |
| Dependency inversion, replaceable infrastructure | Yes, via ports | Persistence and API are postponed rather than abstracted early |
| No premature microservices, brokers | Yes | None |
| Architecture tests | Yes, extended (module_dependencies.md) | None |

## 4. Key ports (Protocols)
- `ObservationSource`: yields `ObservationBatch` in time order. Implementations: simulator, file
  adapter (later), live adapter (later).
- `Detector`: `update(batch) -> list[Alarm]`, stateful, causal.
- `AlarmSink`: receives alarms (evaluation collector, log, later alert channel).
- `GroundTruthStore`: private to `evaluation`; in-memory first.

## 5. Multi-domain check (design-level, untested)
Walk each domain through the architecture to see what the core needs and what the profile supplies.

| Step | Smart city | Automotive | IT infrastructure | Core needs |
|---|---|---|---|---|
| Entities | sensors, road segments, districts | ECUs, battery, vehicle | services, hosts | `Entity(kind)` only |
| Channels | counts, PM2.5; weather as context | temperatures, voltage; ambient and load as context | CPU, latency; release and traffic as context | `Channel(value_type, role)` |
| Events | incident report | DTC | error log after template extraction | event channel |
| Declared relations | adjacency | wiring | call graph | `Relation(origin=declared)` |
| Faults for the simulator | blocked road, sensor drift | failing cell, ECU fault | memory leak, dependency failure | `ScenarioSpec` fragments from profile |
| Domain code in the core | none | none | none (log parsing in profile adapter) | required property |

Result: the architecture does not require domain logic in the core, **if** these remain true:
(a) validation and unit handling stay in profiles, (b) log and code parsing stay in adapters,
(c) "what is a fault" is defined in the profile's scenario fragments. Whether the *method* performs
across domains is experiment E5, not an architectural claim.

What cannot realistically be shared: tuned thresholds, learned dynamics, labels, fault semantics,
latency and safety requirements.

## 6. What stays, changes and goes (summary of audit follow-through)
- **Stays:** boundary-test mechanism and its self-checks, ground-truth isolation, settings and
  logging code, strict typing and linting, ADR practice, `uv` workflow (ADR-0006).
- **Changes:** module list (ADR-0011), data vocabulary (ADR-0008), event scope (ADR-0010),
  settings to make persistence optional.
- **Goes or postponed:** device management, ingestion APIs, REST, Postgres telemetry, unit-conversion
  registry in the core, intelligence/temporal/prediction as separate modules.

## 7. Risks of this architecture
- The shared vocabulary may be wrong; the expressiveness test (E5) can force a change early.
- Four modules may still be one too many for a tiny team; `profiles` could start as a package inside
  `experiments/` and be promoted later. I recommend starting with `profiles` as a module only if
  the first two profiles are written in the first prototype; otherwise defer it.
- Pre-registration and manifests add overhead; skipping them would remove the project's main
  protection against fooling itself.
