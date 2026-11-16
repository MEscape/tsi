"""What a detector side may see of a simulated run: observations and optional topology only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from tsi.modules.simulation.contracts.scenario import ScenarioSpec
from tsi.shared.domain.model import Channel, Entity, ObservationBatch, Relation


@dataclass(frozen=True)
class ObservationRun:
    """Label-free output of a scenario. Contains no ground truth by construction."""

    scenario_hash: str
    entities: tuple[Entity, ...]
    channels: tuple[Channel, ...]
    declared_relations: tuple[Relation, ...]
    observations: ObservationBatch


class ScenarioGenerator(Protocol):
    def generate(self, spec: ScenarioSpec) -> ObservationRun: ...
