"""Runs scenarios. Implements ``ScenarioGenerator`` (observations only) and
``GroundTruthProvider`` (private to evaluation) as two separate entry points, so ground truth never
travels with the observations."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from functools import lru_cache

import numpy as np

from tsi.modules.simulation.contracts.ground_truth import (
    GroundTruth,
    RelationFault,
    TrueRelation,
    ValueAnomaly,
)
from tsi.modules.simulation.contracts.observations import ObservationRun
from tsi.modules.simulation.contracts.scenario import ScenarioSpec
from tsi.modules.simulation.domain import generator
from tsi.shared.domain.model import (
    Channel,
    Entity,
    ObservationBatch,
    ObservationStatus,
    Relation,
    RelationOrigin,
    ValueType,
)

#: Entity kind used by the generic profile; real profiles bring their own kinds.
GENERIC_KIND = "generic"


def scenario_hash(spec: ScenarioSpec) -> str:
    """Stable identity of a scenario specification (canonical JSON, SHA-256)."""
    canonical = json.dumps(spec.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def entity_id(index: int) -> str:
    return f"e{index}"


def channel_id(index: int) -> str:
    return f"e{index}.value"


def _params(spec: ScenarioSpec) -> generator.GeneratorParams:
    steps = spec.n_steps
    return generator.GeneratorParams(
        seed=spec.seed,
        n_entities=spec.n_entities,
        n_steps=steps,
        autocorrelation=spec.autocorrelation,
        seasonal_amplitude=spec.seasonal_amplitude,
        seasonal_period_steps=spec.seasonal_period_steps,
        base_correlations=tuple((r.a, r.b, r.rho) for r in spec.relations),
        changes=tuple(
            generator.CorrelationChange(
                a=c.a,
                b=c.b,
                start=c.start_step,
                end=c.end_step if c.end_step is not None else steps,
                rho=c.rho,
            )
            for c in spec.relation_changes
        ),
        spikes=tuple(
            generator.Spike(entity=s.entity, step=s.step, magnitude=s.magnitude)
            for s in spec.spikes
        ),
        level_shifts=tuple(
            generator.LevelShift(
                entity=s.entity, start=s.start_step, end=s.end_step, magnitude=s.magnitude
            )
            for s in spec.level_shifts
        ),
    )


@lru_cache(maxsize=16)
def _simulate(spec: ScenarioSpec) -> generator.SimulationOutput:
    return generator.simulate(_params(spec))


class Simulator:
    """Deterministic simulator: the same spec (and library lock) yields identical output."""

    def generate(self, spec: ScenarioSpec) -> ObservationRun:
        output = _simulate(spec)
        n = spec.n_entities
        start = np.datetime64(spec.start.replace(tzinfo=None), "ns")
        times = start + np.arange(spec.n_steps) * np.timedelta64(spec.step_seconds, "s")
        batch = ObservationBatch(
            channel_ids=tuple(channel_id(i) for i in range(n)),
            times=times,
            values=output.values,
            status=np.full(output.values.shape, ObservationStatus.OK, dtype=np.uint8),
        )
        declared = (
            tuple(
                Relation(
                    src=entity_id(r.a),
                    dst=entity_id(r.b),
                    kind="correlated_with",
                    directed=False,
                    origin=RelationOrigin.DECLARED,
                )
                for r in spec.relations
            )
            if spec.declare_topology
            else ()
        )
        return ObservationRun(
            scenario_hash=scenario_hash(spec),
            entities=tuple(Entity(id=entity_id(i), kind=GENERIC_KIND) for i in range(n)),
            channels=tuple(
                Channel(id=channel_id(i), entity_id=entity_id(i), value_type=ValueType.NUMERIC)
                for i in range(n)
            ),
            declared_relations=declared,
            observations=batch,
        )

    def ground_truth(self, spec: ScenarioSpec) -> GroundTruth:
        output = _simulate(spec)

        def at(step: int) -> datetime:
            return spec.start + timedelta(seconds=step * spec.step_seconds)

        return GroundTruth(
            scenario_hash=scenario_hash(spec),
            initial_relations=tuple(
                TrueRelation(entity_a=entity_id(r.a), entity_b=entity_id(r.b), rho=r.rho)
                for r in spec.relations
            ),
            relation_faults=tuple(
                RelationFault(
                    entity_a=entity_id(c.a),
                    entity_b=entity_id(c.b),
                    start_step=c.start,
                    end_step=c.end,
                    start_time=at(c.start),
                    end_time=at(c.end),
                    rho_before=c.rho_before,
                    rho_after=c.rho_after,
                )
                for c in output.applied_changes
            ),
            value_anomalies=(
                *(
                    ValueAnomaly(
                        channel_id=channel_id(s.entity),
                        kind="spike",
                        start_step=s.step,
                        end_step=s.step + 1,
                        start_time=at(s.step),
                        end_time=at(s.step + 1),
                        magnitude=s.magnitude,
                    )
                    for s in spec.spikes
                ),
                *(
                    ValueAnomaly(
                        channel_id=channel_id(s.entity),
                        kind="level_shift",
                        start_step=s.start_step,
                        end_step=s.end_step,
                        start_time=at(s.start_step),
                        end_time=at(s.end_step),
                        magnitude=s.magnitude,
                    )
                    for s in spec.level_shifts
                ),
            ),
        )
