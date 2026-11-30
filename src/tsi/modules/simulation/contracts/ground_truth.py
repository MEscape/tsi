"""Ground truth of a simulated run. Private to ``evaluation`` (ADR-0002, ADR-0011).

Nothing outside ``evaluation`` and the simulation internals may import this module; the
architecture rule ``ground-truth-isolation`` enforces it. It is deliberately not re-exported from
``tsi.modules.simulation.contracts``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

from tsi.modules.simulation.contracts.scenario import ScenarioSpec


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TrueRelation(_Frozen):
    entity_a: str
    entity_b: str
    rho: float


class RelationFault(_Frozen):
    """A true change of one relation during ``[start_step, end_step)``."""

    entity_a: str
    entity_b: str
    start_step: int
    end_step: int
    start_time: datetime
    end_time: datetime
    rho_before: float
    rho_after: float
    ramp_steps: int = 0
    lag: int = 0


class ObservationFault(_Frozen):
    """An observation-process fault (stuck, offset, outage), separate from system anomalies."""

    channel_id: str
    kind: Literal["stuck", "offset", "outage"]
    start_step: int
    end_step: int
    start_time: datetime
    end_time: datetime
    magnitude: float = 0.0


class ValueAnomaly(_Frozen):
    """A point or level anomaly on a single channel during ``[start_step, end_step)``."""

    channel_id: str
    kind: Literal["spike", "level_shift"]
    start_step: int
    end_step: int
    start_time: datetime
    end_time: datetime
    magnitude: float


class RegimeChange(_Frozen):
    """A **legitimate** change of operating mode (never a fault). The context reports the new mode
    from ``step``; the process follows over ``transition_steps`` steps."""

    step: int
    time: datetime
    from_mode: int
    to_mode: int
    transition_steps: int


class GroundTruth(_Frozen):
    scenario_hash: str
    initial_relations: tuple[TrueRelation, ...]
    relation_faults: tuple[RelationFault, ...]
    value_anomalies: tuple[ValueAnomaly, ...]
    regime_changes: tuple[RegimeChange, ...] = ()
    observation_faults: tuple[ObservationFault, ...] = ()


class GroundTruthProvider(Protocol):
    def ground_truth(self, spec: ScenarioSpec) -> GroundTruth: ...
