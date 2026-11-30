"""Tests for online ACI threshold calibration (C-01/C-02/E4)."""

from __future__ import annotations

import numpy as np
import pytest

from tsi.bootstrap.wiring import baseline_factories, make_simulator
from tsi.modules.detection.application.calibration import (
    OnlineCalibratedDetector,
    OnlineCalibrationConfig,
)
from tsi.modules.detection.contracts.alarm import Alarm
from tsi.modules.evaluation.domain.matching import calibration_error
from tsi.modules.simulation.application.scenarios import c0_clean, s4_gradual_drift
from tsi.shared.domain.model import ObservationBatch


class _SyntheticDriftDetector:
    """Emits one alarm per step with drifting baseline score to test ACI rate control directly."""

    def __init__(self, scores: np.ndarray) -> None:
        self._scores = scores
        self._seen = 0

    @property
    def detector_id(self) -> str:
        return "synthetic-drift"

    def config(self) -> dict[str, object]:
        return {"detector": self.detector_id}

    def update(self, batch: ObservationBatch) -> list[Alarm]:
        from datetime import UTC, datetime, timedelta

        alarms: list[Alarm] = []
        base = datetime(2026, 1, 1, tzinfo=UTC)
        for i in range(batch.n_rows):
            step = self._seen + i
            alarms.append(
                Alarm(
                    detector_id=self.detector_id,
                    step=step,
                    time=base + timedelta(seconds=60 * step),
                    kind="channel",
                    channels=(batch.channel_ids[0],),
                    score=float(self._scores[step]),
                )
            )
        self._seen += batch.n_rows
        return alarms


class TestOnlineCalibration:
    def test_aci_controls_empirical_alarm_rate_under_linear_score_drift(self) -> None:
        rng = np.random.default_rng(42)
        n = 3000
        # Non-stationary drifting score stream: mean drifts from 0.0 to +5.0!
        scores = np.linspace(0.0, 5.0, n) + rng.standard_normal(n) * 0.5
        batch = ObservationBatch(
            ("s0",),
            np.datetime64("2026-01-01T00:00:00", "ns") + np.arange(n) * np.timedelta64(60, "s"),
            scores[:, None],
            np.zeros((n, 1), dtype=np.uint8),
        )
        cfg = OnlineCalibrationConfig(
            target_rate=0.05, gamma=0.02, history_size=200, warmup_steps=100, eval_stride=1
        )
        cal = OnlineCalibratedDetector(_SyntheticDriftDetector(scores), cfg)
        alarms = cal.update(batch)

        empirical_rate = len(alarms) / (n - cfg.warmup_steps)
        assert calibration_error(empirical_rate, cfg.target_rate) <= 0.25

    def test_aci_wrapper_is_chunk_invariant_and_causal(self) -> None:
        sim = make_simulator()
        run = sim.generate(s4_gradual_drift(701, n_steps=1500))
        m2r_factory = baseline_factories()["m2r"]
        cfg = OnlineCalibrationConfig(target_rate=0.02, gamma=0.01, warmup_steps=40, eval_stride=5)

        whole = OnlineCalibratedDetector(m2r_factory(run.channels), cfg).update(run.observations)
        chunked_det = OnlineCalibratedDetector(m2r_factory(run.channels), cfg)
        chunked: list[Alarm] = []
        for s in range(0, run.observations.n_rows, 77):
            chunked.extend(
                chunked_det.update(run.observations.slice(s, min(s + 77, run.observations.n_rows)))
            )

        assert [(a.step, a.channels, round(a.score, 10)) for a in chunked] == [
            (a.step, a.channels, round(a.score, 10)) for a in whole
        ]
        # Clean run stays finite and well-formed.
        clean = sim.generate(c0_clean(901, n_steps=1500))
        clean_alarms = OnlineCalibratedDetector(m2r_factory(clean.channels), cfg).update(
            clean.observations
        )
        assert all(np.isfinite(a.score) and a.score > 0.0 for a in clean_alarms)

    def test_rejects_invalid_config(self) -> None:
        det = baseline_factories()["m0"](())
        with pytest.raises(ValueError, match="target_rate"):
            OnlineCalibratedDetector(det, OnlineCalibrationConfig(target_rate=0.0))
        with pytest.raises(ValueError, match="gamma"):
            OnlineCalibratedDetector(det, OnlineCalibrationConfig(gamma=0.0))
