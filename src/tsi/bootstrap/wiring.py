"""Composition root for experiments: builds the concrete simulator, detectors and runner.

Only ``bootstrap`` and ``experiments/`` may know several modules at once (ADR-0009, ADR-0011).
Experiments import from here instead of reaching into module internals.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from tsi.modules.detection.application.calibration import (
    OnlineCalibratedDetector,
    OnlineCalibrationConfig,
)
from tsi.modules.detection.baselines import (
    ChannelZScore,
    RollingCorrelationChange,
    StaticVarConfig,
    StaticVarDeviation,
)
from tsi.modules.detection.contracts import Detector
from tsi.modules.evaluation.application.runner import ExperimentRunner
from tsi.modules.simulation.application.scenarios import (
    c0_clean,
    c1_clean,
    s0_value_anomalies,
    s1_relation_change,
    s1b_lagged_coupling,
    s2_regime_changes,
    s3a_faults_in_stable_regimes,
    s3b_fault_at_regime_change,
    s4_gradual_drift,
    s5_observation_faults,
    s6_missingness,
)
from tsi.modules.simulation.application.simulator import Simulator
from tsi.shared.domain.model import Channel

__all__ = [
    "OnlineCalibratedDetector",
    "OnlineCalibrationConfig",
    "baseline_factories",
    "c0_clean",
    "c1_clean",
    "make_runner",
    "make_simulator",
    "s0_value_anomalies",
    "s1_relation_change",
    "s1b_lagged_coupling",
    "s2_regime_changes",
    "s3a_faults_in_stable_regimes",
    "s3b_fault_at_regime_change",
    "s4_gradual_drift",
    "s5_observation_faults",
    "s6_missingness",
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
