"""Scenario specification: pure data describing a simulated system (no labels, no logic)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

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
    correlation of the pair is ``rho``. Marginal means and variances are unaffected."""

    a: int = Field(ge=0)
    b: int = Field(ge=0)
    start_step: int = Field(ge=0)
    end_step: int | None = None
    rho: float = Field(gt=-1.0, lt=1.0)

    @model_validator(mode="after")
    def _valid(self) -> RelationChangeSpec:
        if self.a == self.b:
            raise ValueError("a relation must connect two different entities")
        if self.end_step is not None and self.end_step <= self.start_step:
            raise ValueError("end_step must be greater than start_step")
        return self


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
        pairs = [frozenset((r.a, r.b)) for r in self.relations]
        if len(set(pairs)) != len(pairs):
            raise ValueError("each pair of entities may appear only once in relations")
        return self
