"""Tests for S1b (lagged coupling), S4 (gradual drift), S5 (observation faults), S6 (missingness),
and NaN-robust pairwise correlation / VAR(1) statistics."""

from __future__ import annotations

import numpy as np
import pytest

from tsi.bootstrap.wiring import baseline_factories, make_runner, make_simulator
from tsi.modules.detection.domain.rolling import correlation_matrix, fit_var1, var1_residuals
from tsi.modules.evaluation.contracts import ExperimentSettings
from tsi.modules.simulation.application.scenarios import (
    s1b_lagged_coupling,
    s4_gradual_drift,
    s5_observation_faults,
    s6_missingness,
)
from tsi.shared.domain.model import ObservationStatus

SIM = make_simulator()
RUNNER = make_runner()
FACTORIES = baseline_factories()
SETTINGS = ExperimentSettings()


class TestNanRobustRollingStats:
    def test_pairwise_correlation_recovers_correlation_under_30pct_missingness(self) -> None:
        rng = np.random.default_rng(7)
        a = rng.standard_normal(500)
        b = 0.85 * a + np.sqrt(1 - 0.85**2) * rng.standard_normal(500)
        rest = rng.standard_normal((500, 6))
        win = np.column_stack([a, b, rest])
        win[rng.random(win.shape) < 0.30] = np.nan

        corr = correlation_matrix(win, min_rows=50)
        assert corr is not None
        assert abs(corr[0, 1] - 0.85) < 0.08
        assert np.all(np.isfinite(corr))

    def test_var1_fit_and_residuals_work_under_25pct_missingness(self) -> None:
        rng = np.random.default_rng(9)
        x = np.zeros((500, 8))
        for t in range(1, 500):
            x[t] = 0.7 * x[t - 1] + np.sqrt(1 - 0.49) * rng.standard_normal(8)
        x[rng.random(x.shape) < 0.25] = np.nan

        coeffs = fit_var1(x, ridge=1e-6)
        assert coeffs is not None
        assert abs(float(np.diag(coeffs).mean()) - 0.7) < 0.12
        res = var1_residuals(x, coeffs)
        # Roughly 0.75^2 = 56% of entries should be finite (not 0.75^16 = 1%).
        assert float(np.mean(~np.isnan(res))) > 0.45


class TestExtendedScenarios:
    def test_s1b_lagged_coupling_is_detected_by_m2_lag_coefficients(self) -> None:
        spec = s1b_lagged_coupling(701)
        truth = SIM.ground_truth(spec)
        assert len(truth.relation_faults) == 2
        assert all(f.lag == 1 for f in truth.relation_faults)

        result = RUNNER.run(spec, [FACTORIES["m2"]], SETTINGS)
        assert result.results[0].strict.recall is not None
        assert result.results[0].strict.recall >= 0.5

    def test_s4_gradual_drift_ramps_correlation_and_records_ramp_steps(self) -> None:
        spec = s4_gradual_drift(701, ramp_steps=300)
        truth = SIM.ground_truth(spec)
        assert len(truth.relation_faults) == 2
        assert all(f.ramp_steps == 300 for f in truth.relation_faults)

        result = RUNNER.run(spec, [FACTORIES["m2r"]], SETTINGS)
        assert result.results[0].strict.recall is not None
        assert result.results[0].strict.recall >= 0.5

    def test_s5_observation_faults_are_separate_from_system_anomalies(self) -> None:
        spec = s5_observation_faults(701)
        run = SIM.generate(spec)
        truth = SIM.ground_truth(spec)

        assert truth.relation_faults == ()
        assert truth.value_anomalies == ()
        assert {f.kind for f in truth.observation_faults} == {"stuck", "offset", "outage"}
        # Outage cells are MISSING / NaN; stuck cells are constant.
        for f in truth.observation_faults:
            col_idx = run.observations.channel_ids.index(f.channel_id)
            seg = run.observations.values[f.start_step : f.end_step, col_idx]
            stat = run.observations.status[f.start_step : f.end_step, col_idx]
            if f.kind == "outage":
                assert np.all(np.isnan(seg))
                assert np.all(stat == ObservationStatus.MISSING)
            elif f.kind == "stuck":
                assert np.all(seg == seg[0])

    @pytest.mark.parametrize(("rate", "burst"), [(0.25, 1), (0.25, 10)])
    def test_s6_missingness_preserves_invariants_is_label_free_and_survives_m2r(
        self, rate: float, burst: int
    ) -> None:
        spec = s6_missingness(701, missing_rate=rate, burst_length=burst)
        run = SIM.generate(spec)
        empirical_rate = float(np.mean(run.observations.status == ObservationStatus.MISSING))
        assert 0.15 < empirical_rate < 0.35
        # Missingness must not leak fault labels (E0 classifier AUROC < 0.55).
        assert RUNNER.metadata_leakage_auroc(spec) < 0.55
        # M2r detects changes without crashing even at 25% missingness.
        res = RUNNER.run(spec, [FACTORIES["m2r"]], SETTINGS)
        assert res.results[0].strict.recall is not None
        assert res.results[0].strict.recall >= 0.5
