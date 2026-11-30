"""Established methods maintained and tested like production code (ADR-0009)."""

from tsi.modules.detection.baselines.m0_zscore import ChannelZScore, ZScoreConfig
from tsi.modules.detection.baselines.m1_rolling_correlation import (
    RollingCorrelationChange,
    RollingCorrelationConfig,
)
from tsi.modules.detection.baselines.m2_static_var import StaticVarConfig, StaticVarDeviation
from tsi.modules.detection.baselines.m2e_residual_energy import (
    ResidualEnergyConfig,
    ResidualEnergyDeviation,
)
from tsi.modules.detection.baselines.m2x_varx import (
    BaselineDiagnostics,
    ExogenousShiftReference,
    StaticVarxDeviation,
    VarxConfig,
    diagnose_training_window,
    estimate_exogenous_shift,
)

__all__ = [
    "BaselineDiagnostics",
    "ChannelZScore",
    "ExogenousShiftReference",
    "ResidualEnergyConfig",
    "ResidualEnergyDeviation",
    "RollingCorrelationChange",
    "RollingCorrelationConfig",
    "StaticVarConfig",
    "StaticVarDeviation",
    "StaticVarxDeviation",
    "VarxConfig",
    "ZScoreConfig",
    "diagnose_training_window",
    "estimate_exogenous_shift",
]
