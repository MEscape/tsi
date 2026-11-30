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
    ObservationFault,
    RegimeChange,
    RelationFault,
    TrueRelation,
    ValueAnomaly,
)
from tsi.modules.simulation.contracts.observations import ObservationRun
from tsi.modules.simulation.contracts.scenario import ScenarioSpec
from tsi.modules.simulation.domain import generator
from tsi.shared.domain.model import (
    Channel,
    ChannelRole,
    Entity,
    ObservationBatch,
    ObservationStatus,
    Relation,
    RelationOrigin,
    ValueType,
)

#: Entity kind used by the generic profile; real profiles bring their own kinds.
GENERIC_KIND = "generic"

#: Entity and channel of the operating-mode context (ADR-0013).
CONTEXT_ENTITY = "ctx"
CONTEXT_CHANNEL = "ctx.mode"


def scenario_hash(spec: ScenarioSpec) -> str:
    """Stable identity of a scenario specification (canonical JSON, SHA-256)."""
    dumped = spec.model_dump(mode="json")
    for optional in ("context", "missingness"):
        if dumped.get(optional) is None:
            dumped.pop(optional, None)
    for empty_seq in ("lagged_relations", "lagged_changes", "observation_faults"):
        if not dumped.get(empty_seq):
            dumped.pop(empty_seq, None)
    for change in dumped.get("relation_changes", ()):
        if change.get("ramp_steps", 0) == 0:
            change.pop("ramp_steps", None)
    canonical = json.dumps(dumped, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def entity_id(index: int) -> str:
    return f"e{index}"


def channel_id(index: int) -> str:
    return f"e{index}.value"


def _modes(spec: ScenarioSpec) -> tuple[generator.Mode, ...]:
    if spec.context is None:
        return ()
    return tuple(
        generator.Mode(
            relations=tuple((r.a, r.b, r.rho) for r in mode.relations), mean_shift=mode.mean_shift
        )
        for mode in spec.context.modes
    )


def _params(spec: ScenarioSpec) -> generator.GeneratorParams:
    steps = spec.n_steps
    context = spec.context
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
                ramp=c.ramp_steps,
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
        modes=_modes(spec),
        initial_mode=context.initial_mode if context else 0,
        switches=tuple(
            generator.Switch(step=w.step, mode=w.mode, transition=w.transition_steps)
            for w in (context.switches if context else ())
        ),
        lagged_base=tuple(
            generator.LaggedCoupling(
                src=r.src,
                dst=r.dst,
                weight=r.weight,
                start=r.start_step,
                end=r.end_step if r.end_step is not None else steps,
            )
            for r in spec.lagged_relations
        ),
        lagged_changes=tuple(
            generator.LaggedCoupling(
                src=r.src,
                dst=r.dst,
                weight=r.weight,
                start=r.start_step,
                end=r.end_step if r.end_step is not None else steps,
            )
            for r in spec.lagged_changes
        ),
        observation_faults=tuple(
            generator.ObservationFaultParam(
                entity=f.entity,
                kind=f.kind,
                start=f.start_step,
                end=f.end_step,
                magnitude=f.magnitude,
            )
            for f in spec.observation_faults
        ),
        missingness=(
            generator.MissingnessParam(
                rate=spec.missingness.rate, burst_length=spec.missingness.burst_length
            )
            if spec.missingness is not None
            else None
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
        channel_ids = [channel_id(i) for i in range(n)]
        channels = [
            Channel(id=channel_id(i), entity_id=entity_id(i), value_type=ValueType.NUMERIC)
            for i in range(n)
        ]
        entities = [Entity(id=entity_id(i), kind=GENERIC_KIND) for i in range(n)]
        values = output.values
        if output.context is not None:
            values = np.column_stack([values, output.context])
            channel_ids.append(CONTEXT_CHANNEL)
            channels.append(
                Channel(
                    id=CONTEXT_CHANNEL,
                    entity_id=CONTEXT_ENTITY,
                    value_type=ValueType.CATEGORICAL,
                    role=ChannelRole.CONTEXT,
                )
            )
            entities.append(Entity(id=CONTEXT_ENTITY, kind=GENERIC_KIND))
        status = np.where(np.isnan(values), ObservationStatus.MISSING, ObservationStatus.OK).astype(
            np.uint8
        )
        batch = ObservationBatch(
            channel_ids=tuple(channel_ids),
            times=times,
            values=values,
            status=status,
        )
        declared_pairs = (
            spec.context.modes[spec.context.initial_mode].relations
            if spec.context is not None
            else spec.relations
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
                for r in declared_pairs
            )
            if spec.declare_topology
            else ()
        )
        return ObservationRun(
            scenario_hash=scenario_hash(spec),
            entities=tuple(entities),
            channels=tuple(channels),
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
                for r in (
                    spec.context.modes[spec.context.initial_mode].relations
                    if spec.context is not None
                    else spec.relations
                )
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
                    ramp_steps=c.ramp,
                    lag=c.lag,
                )
                for c in output.applied_changes
            ),
            regime_changes=tuple(
                RegimeChange(
                    step=w.step,
                    time=at(w.step),
                    from_mode=w.from_mode,
                    to_mode=w.to_mode,
                    transition_steps=w.transition,
                )
                for w in output.applied_switches
            ),
            observation_faults=tuple(
                ObservationFault(
                    channel_id=channel_id(f.entity),
                    kind=f.kind,
                    start_step=f.start_step,
                    end_step=f.end_step,
                    start_time=at(f.start_step),
                    end_time=at(f.end_step),
                    magnitude=f.magnitude,
                )
                for f in spec.observation_faults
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
