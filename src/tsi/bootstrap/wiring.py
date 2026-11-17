"""Composition root for experiments: builds the concrete simulator, detectors and runner.

Only ``bootstrap`` and ``experiments/`` may know several modules at once (ADR-0009, ADR-0011).
Experiments import from here instead of reaching into module internals.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from tsi.modules.detection.baselines import (
    ChannelZScore,
    RollingCorrelationChange,
    StaticVarConfig,
    StaticVarDeviation,
)
from tsi.modules.detection.contracts import Detector
from tsi.modules.evaluation.application.runner import ExperimentRunner
from tsi.modules.simulation.application.scenarios import s0_value_anomalies, s1_relation_change
from tsi.modules.simulation.application.simulator import Simulator
from tsi.shared.domain.model import Channel

__all__ = [
    "baseline_factories",
    "make_runner",
    "make_simulator",
    "s0_value_anomalies",
    "s1_relation_change",
]


def make_simulator() -> Simulator:
    return Simulator()


def make_runner() -> ExperimentRunner:
    simulator = make_simulator()
    return ExperimentRunner(generator=simulator, truth=simulator)


def baseline_factories() -> dict[str, Callable[[Sequence[Channel]], Detector]]:
    """The baselines of the protocol, keyed by short name. Each factory takes the channel
    declarations of the stream, as a deployed detector would know them."""
    return {
        "m0": lambda channels: ChannelZScore(channels=channels),
        "m1": lambda channels: RollingCorrelationChange(channels=channels),
        "m2": lambda channels: StaticVarDeviation(channels=channels),
        "m2r": lambda channels: StaticVarDeviation(
            StaticVarConfig(variant="residual"), channels=channels
        ),
    }
