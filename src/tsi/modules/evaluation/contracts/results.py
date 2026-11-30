"""Settings and results of an experiment run (pure data)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ExperimentSettings(_Frozen):
    """Evaluation parameters; defaults match protocol v1.0 (section 7 & amendment A6)."""

    protocol_version: str = "1.0"
    tolerance_steps: int = Field(default=200, ge=1)
    merge_gap_steps: int = Field(default=50, ge=0)
    target_far_per_1000: float = Field(default=1.0, ge=0.0)
    chunk_rows: int = Field(default=100, ge=1)


class OperatingPoint(_Frozen):
    mode: str
    threshold: float | None  # None stands for "no alarms" (threshold above every score)
    n_events: int
    n_detected: int
    recall: float | None
    n_episodes: int
    n_false_episodes: int
    precision: float | None
    f1: float | None
    far_per_1000: float
    median_delay_steps: float | None
    far_rc: float | None = None  # false episodes per legitimate regime change (None: no regimes)
    arl0_steps: float | None = None  # average run length on fault-free stretches (A3b)
    arl1_steps: float | None = None  # mean detection delay over detected events (A3b)


class DetectorResult(_Frozen):
    detector_id: str
    config_hash: str
    n_alarms: int
    strict: OperatingPoint
    lenient: OperatingPoint


class RunResult(_Frozen):
    scenario_name: str
    scenario_hash: str
    seed: int
    n_steps: int
    n_true_events: int
    n_regime_changes: int = 0
    #: ``oracle_matched_far`` (threshold chosen with ground truth) or ``calibrated`` (fixed on clean
    #: calibration runs, protocol amendment A5b).
    operating_point: str = "oracle_matched_far"
    results: tuple[DetectorResult, ...]


class RunManifest(_Frozen):
    """Everything needed to trace a set of runs back to code, data and protocol."""

    protocol_version: str
    code_revision: str
    lock_hash: str
    settings: ExperimentSettings
    runs: tuple[RunResult, ...]
    protocol_hash: str | None = None
    python_version: str | None = None
    platform_info: str | None = None
