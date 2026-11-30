"""Scenario specification: pure data describing a simulated system (no labels, no logic)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RelationSpec(_Frozen):
    """A correlation ``rho`` between the channels of entities ``a`` and ``b`` (indices)."""

    a: int = Field(ge=0)
    b: int = Field(ge=0)
    rho: float = Field(gt=-1.0, lt=1.0)

    @model_validator(mode="after")
    def _distinct_entities(self) -> RelationSpec:
        if self.a == self.b:
            raise ValueError("a relation must connect two different entities")
        return self


class RelationChangeSpec(_Frozen):
    """From ``start_step`` (inclusive) to ``end_step`` (exclusive, default: end of run) the
    correlation of the pair changes to ``rho`` (linearly over ``ramp_steps`` when > 0, or abruptly
    when 0). Marginal means and variances are unaffected."""

    a: int = Field(ge=0)
    b: int = Field(ge=0)
    start_step: int = Field(ge=0)
    end_step: int | None = None
    rho: float = Field(gt=-1.0, lt=1.0)
    ramp_steps: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _valid(self) -> RelationChangeSpec:
        if self.a == self.b:
            raise ValueError("a relation must connect two different entities")
        if self.end_step is not None and self.end_step <= self.start_step:
            raise ValueError("end_step must be greater than start_step")
        return self


class LaggedRelationSpec(_Frozen):
    """A directed lag-1 coupling ``weight`` from ``src`` to ``dst`` active during
    ``[start_step, end_step)`` (default: whole run). Used by scenario S1b (protocol A3c)."""

    src: int = Field(ge=0)
    dst: int = Field(ge=0)
    weight: float = Field(gt=-0.95, lt=0.95)
    start_step: int = Field(default=0, ge=0)
    end_step: int | None = None

    @model_validator(mode="after")
    def _valid(self) -> LaggedRelationSpec:
        if self.src == self.dst:
            raise ValueError("a lagged relation must connect two different entities")
        if self.end_step is not None and self.end_step <= self.start_step:
            raise ValueError("end_step must be greater than start_step")
        return self


class ObservationFaultSpec(_Frozen):
    """An observation-process fault on one entity during ``[start_step, end_step)`` (ADR-0002).

    ``kind`` is ``stuck`` (holds last value), ``offset`` (adds ``magnitude`` stds), or ``outage``
    (emits MISSING / NaN). Labelled separately from system anomalies in ground truth."""

    entity: int = Field(ge=0)
    kind: Literal["stuck", "offset", "outage"]
    start_step: int = Field(ge=0)
    end_step: int
    magnitude: float = 0.0

    @model_validator(mode="after")
    def _valid(self) -> ObservationFaultSpec:
        if self.end_step <= self.start_step:
            raise ValueError("end_step must be greater than start_step")
        if self.kind == "offset" and self.magnitude == 0.0:
            raise ValueError("offset fault requires a non-zero magnitude")
        return self


class MissingnessSpec(_Frozen):
    """Independent random or burst missingness injected into signal channels (scenario S6)."""

    rate: float = Field(ge=0.0, lt=1.0)
    burst_length: int = Field(default=1, ge=1)


class SpikeSpec(_Frozen):
    """A single-step additive spike of ``magnitude`` standard deviations on one entity."""

    entity: int = Field(ge=0)
    step: int = Field(ge=0)
    magnitude: float

    @field_validator("magnitude")
    @classmethod
    def _non_zero(cls, value: float) -> float:
        if value == 0.0:
            raise ValueError("magnitude must not be zero")
        return value


class LevelShiftSpec(_Frozen):
    """An additive level shift of ``magnitude`` standard deviations over ``[start, end)``."""

    entity: int = Field(ge=0)
    start_step: int = Field(ge=0)
    end_step: int
    magnitude: float

    @model_validator(mode="after")
    def _valid(self) -> LevelShiftSpec:
        if self.end_step <= self.start_step:
            raise ValueError("end_step must be greater than start_step")
        if self.magnitude == 0.0:
            raise ValueError("magnitude must not be zero")
        return self


class ModeSpec(_Frozen):
    """An operating mode: the correlations of the signal pairs while it is in force and an optional
    mean shift (in standard deviations) of every signal."""

    relations: tuple[RelationSpec, ...] = ()
    mean_shift: float = 0.0


class ContextSwitchSpec(_Frozen):
    """From ``step`` the context reports ``mode``. The process follows over ``transition_steps``
    steps (0: at once) by a linear blend of the old and the new structure, so the context signal
    jumps while the system changes gradually."""

    step: int = Field(ge=0)
    mode: int = Field(ge=0)
    transition_steps: int = Field(default=0, ge=0)


class ContextSpec(_Frozen):
    """Legitimate operating-mode changes. They are never faults (ADR-0013)."""

    modes: tuple[ModeSpec, ...] = Field(min_length=2)
    initial_mode: int = Field(default=0, ge=0)
    switches: tuple[ContextSwitchSpec, ...] = ()


class ScenarioSpec(_Frozen):
    """Everything needed to regenerate a scenario bit for bit (together with the library lock)."""

    name: str = Field(min_length=1)
    seed: int = Field(ge=0)
    n_entities: int = Field(ge=2, le=64)
    n_steps: int = Field(ge=10, le=1_000_000)
    step_seconds: int = Field(default=60, ge=1)
    start: datetime = datetime(2026, 1, 1, tzinfo=UTC)
    autocorrelation: float = Field(default=0.7, ge=0.0, lt=0.99)
    seasonal_amplitude: float = Field(default=0.5, ge=0.0)
    seasonal_period_steps: int = Field(default=1440, ge=2)
    relations: tuple[RelationSpec, ...] = ()
    relation_changes: tuple[RelationChangeSpec, ...] = ()
    spikes: tuple[SpikeSpec, ...] = ()
    level_shifts: tuple[LevelShiftSpec, ...] = ()
    #: Operating modes with a context channel. When set, ``relations`` must be empty: each mode
    #: carries its own structure.
    context: ContextSpec | None = None
    #: Directed lag-1 couplings (baseline and fault changes) for scenario S1b (protocol A3c).
    lagged_relations: tuple[LaggedRelationSpec, ...] = ()
    lagged_changes: tuple[LaggedRelationSpec, ...] = ()
    #: Observation-process faults (stuck, offset, outage) for scenario S5 (ADR-0002).
    observation_faults: tuple[ObservationFaultSpec, ...] = ()
    #: Independent random or burst missingness for scenario S6 (protocol E3).
    missingness: MissingnessSpec | None = None
    #: When true the true initial relations are handed to detectors as declared topology.
    declare_topology: bool = False

    @field_validator("start")
    @classmethod
    def _utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("start must be a timezone-aware UTC datetime")
        return value

    @model_validator(mode="after")
    def _indices_in_range(self) -> ScenarioSpec:
        n, steps = self.n_entities, self.n_steps
        for pair in (
            *((r.a, r.b) for r in self.relations),
            *((c.a, c.b) for c in self.relation_changes),
        ):
            if max(pair) >= n:
                raise ValueError("relation refers to an entity index out of range")
        for change in self.relation_changes:
            end = change.end_step if change.end_step is not None else steps
            if change.start_step >= steps or end > steps:
                raise ValueError("relation change lies outside the run")
        for spike in self.spikes:
            if spike.entity >= n or spike.step >= steps:
                raise ValueError("spike lies outside the run")
        for shift in self.level_shifts:
            if shift.entity >= n or shift.start_step >= steps or shift.end_step > steps:
                raise ValueError("level shift lies outside the run")
        for lag in (*self.lagged_relations, *self.lagged_changes):
            end = lag.end_step if lag.end_step is not None else steps
            if max(lag.src, lag.dst) >= n or lag.start_step >= steps or end > steps:
                raise ValueError("lagged relation lies outside the run or entity range")
        for obs_fault in self.observation_faults:
            if obs_fault.entity >= n or obs_fault.start_step >= steps or obs_fault.end_step > steps:
                raise ValueError("observation fault lies outside the run")
        pairs = [frozenset((r.a, r.b)) for r in self.relations]
        if len(set(pairs)) != len(pairs):
            raise ValueError("each pair of entities may appear only once in relations")
        if self.context is not None:
            self._check_context(self.context)
        return self

    def _check_context(self, context: ContextSpec) -> None:
        if self.relations:
            raise ValueError(
                "with a context, relations belong to the modes; relations must be empty"
            )
        n_modes = len(context.modes)
        if context.initial_mode >= n_modes:
            raise ValueError("initial_mode refers to a mode that does not exist")
        for mode in context.modes:
            pairs = [frozenset((r.a, r.b)) for r in mode.relations]
            if len(set(pairs)) != len(pairs):
                raise ValueError("each pair may appear only once per mode")
            if any(max(r.a, r.b) >= self.n_entities for r in mode.relations):
                raise ValueError("a mode refers to an entity index out of range")
        previous_mode, previous_end = context.initial_mode, -1
        for switch in context.switches:
            if switch.mode >= n_modes:
                raise ValueError("a switch refers to a mode that does not exist")
            if switch.mode == previous_mode:
                raise ValueError("a switch must change the mode")
            if switch.step >= self.n_steps:
                raise ValueError("a switch lies outside the run")
            if switch.step <= previous_end:
                raise ValueError("switches must be in order and must not overlap a transition")
            previous_mode = switch.mode
            previous_end = switch.step + max(switch.transition_steps - 1, 0)
