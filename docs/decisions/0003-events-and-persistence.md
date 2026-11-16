# ADR-0003: Events, delivery semantics and persistence boundary

Status: accepted (2026-11-14); dispatcher details to be refined in stage 2

## Context
An in-process dispatcher gives at-most-once handler execution. If persistence depended on a handler,
a failure between publish and persist would lose data silently.

## Decision
- Ingestion persists the normalized measurement (or rejection record) inside the use case's
  transaction and publishes integration events after commit. Events are notifications, not the
  persistence mechanism. This deliberately deviates from the literal flow
  "Normalization -> event -> Persistence".
- Domain events (inside a module, raised by aggregates) are separate from integration events
  (versioned, immutable Pydantic contracts). The application layer maps one to the other.
- Delivery: synchronous, in-process, after commit, at-most-once per handler. Handler failures are
  isolated, logged with the correlation ID and counted; no retries. Events published by handlers are
  queued, not recursed. No exactly-once claim is made anywhere.
- Upgrade path: transactional outbox, at-least-once delivery, idempotent consumers.
- Envelope: `event_id`, `event_type`, `schema_version`, `occurred_at` (UTC), `source`,
  `correlation_id`, `causation_id`, `payload`. `causation_id` is added to the specified fields
  because retrofitting tracing is costly.

## Consequences
No data loss from handler failure for core persistence; consumers must tolerate missed events until
the outbox exists.
