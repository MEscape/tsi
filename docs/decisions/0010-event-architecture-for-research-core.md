# ADR-0010: Event architecture for the research core (amends ADR-0003)

Status: **accepted** (2026-11-14). Amends ADR-0003; it does not replace it for a future persistent
ingestion service.

## Context
ADR-0003 designed events around ingestion with a database transaction and post-commit publication.
In the redesigned core there is no persistence of observations and the main data path is a pipeline:
a batch goes from a source through detection to alarms. Using events for that path would add
indirection without a requirement. The brief asks to challenge event-driven design where research
or engineering requirements justify it, and not to confuse it with event sourcing.

## Decision
1. **The data path is typed function calls through ports** (`ObservationSource`, `Detector`,
   `AlarmSink`). Batches are passed as values, not as events.
2. **Events are used for notifications across module boundaries**, at coarse granularity, as typed
   immutable contracts: see `architecture/event_catalogue.md` (`ObservationBatchPublished`,
   `AlarmRaised`, `ScenarioGenerated`, `ExperimentRunCompleted`). Consumers: logging, evaluation,
   later monitoring. No module's correctness depends on receiving an event.
3. **Dispatcher:** in-process, synchronous, handler failures isolated and logged, no retries, events
   queued rather than recursed. This keeps ADR-0003's delivery semantics; the transaction wording is
   dropped while there is no persistence. No exactly-once claim.
4. **Domain events inside a module** are introduced only where an aggregate has behaviour worth
   signalling. None are needed now.
5. **Upgrade path unchanged:** a transactional outbox and at-least-once delivery return if a
   persistent ingestion service is built, with a new ADR. No Kafka, RabbitMQ or event sourcing.

## Consequences
Less ceremony in the research path and a smaller event surface to maintain. Event-driven design stays
in the architecture where decoupling helps (alarms, run lifecycle) and is not forced onto the
numerical pipeline.
