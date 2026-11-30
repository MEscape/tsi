"""Online threshold calibration (Adaptive Conformal Inference, gibbs2021aci; backlog C-01/C-02).

Wraps any streaming :class:`Detector` and maintains a causal, chunk-invariant adaptive threshold
``q_t`` targeting a stated alarm rate ``target_rate`` per evaluated step (or episode rate) under
non-stationary score drift (experiment E4).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace

import numpy as np

from tsi.modules.detection.contracts.alarm import Alarm
from tsi.modules.detection.contracts.detector import Detector
from tsi.shared.domain.model import ObservationBatch


@dataclass(frozen=True)
class OnlineCalibrationConfig:
    """Parameters of the Adaptive Conformal Inference (ACI) threshold tracker."""

    target_rate: float = 0.005  # nominal alarm rate per evaluated step (e.g. 1/1000 * stride=5)
    gamma: float = 0.01  # ACI learning rate (gibbs2021aci)
    history_size: int = 200  # sliding window of recent step scores for empirical quantile
    warmup_steps: int = 50  # evaluated steps before calibrated alarms are emitted
    eval_stride: int = 5  # step cadence at which the wrapped detector evaluates scores


class OnlineCalibratedDetector:
    """Streaming ACI wrapper around any :class:`Detector` (causal and chunk-size invariant).

    At each evaluated step ``t``, computes the empirical ``(1 - alpha_t)`` quantile ``q_t`` of
    recent peak scores from the wrapped detector. Emits every alarm with ``score >= q_t`` (with
    ``score`` shifted to ``score - q_t + 1.0`` so calibrated alarms stay positive and comparable
    above threshold 1.0), then updates
    ``alpha_{t+1} = clip(alpha_t + gamma * (target - fired), 0, 1)``.
    """

    def __init__(self, inner: Detector, config: OnlineCalibrationConfig | None = None) -> None:
        self._inner = inner
        self._config = config or OnlineCalibrationConfig()
        if not 0.0 < self._config.target_rate < 1.0:
            raise ValueError("target_rate must be in (0, 1)")
        if self._config.gamma <= 0.0:
            raise ValueError("gamma must be positive")
        self._alpha = self._config.target_rate
        self._history: deque[float] = deque(maxlen=self._config.history_size)
        self._n_seen = 0
        self._n_eval = 0

    @property
    def detector_id(self) -> str:
        return f"{self._inner.detector_id}+aci"

    @property
    def current_alpha(self) -> float:
        return self._alpha

    def config(self) -> Mapping[str, object]:
        return {
            "detector": self.detector_id,
            "inner": dict(self._inner.config()),
            **asdict(self._config),
        }

    def _current_threshold(self) -> float:
        if not self._history:
            return float("inf")
        if self._alpha <= 0.0:
            return float("inf")
        if self._alpha >= 1.0:
            return 0.0
        q = float(np.quantile(np.fromiter(self._history, dtype=np.float64), 1.0 - self._alpha))
        return q

    def update(self, batch: ObservationBatch) -> list[Alarm]:
        raw_alarms = self._inner.update(batch)
        by_step: dict[int, list[Alarm]] = {}
        for alarm in raw_alarms:
            by_step.setdefault(alarm.step, []).append(alarm)

        cfg = self._config
        emitted: list[Alarm] = []
        start_step = self._n_seen
        self._n_seen += batch.n_rows

        for step in range(start_step, self._n_seen):
            step_alarms = by_step.get(step, [])
            is_eval_step = (step + 1) % cfg.eval_stride == 0 or bool(step_alarms)
            if not is_eval_step:
                continue
            peak = max((a.score for a in step_alarms), default=0.0)
            if self._n_eval >= cfg.warmup_steps:
                threshold = self._current_threshold()
                passed = [a for a in step_alarms if a.score >= threshold]
                fired = 1.0 if passed else 0.0
                for a in passed:
                    emitted.append(
                        replace(a, detector_id=self.detector_id, score=a.score - threshold + 1.0)
                    )
                self._alpha = float(
                    np.clip(self._alpha + cfg.gamma * (cfg.target_rate - fired), 0.0, 1.0)
                )
            self._history.append(peak)
            self._n_eval += 1
        return emitted
