"""Validation tests for M2X (StaticVarxDeviation) robustness and M2e (ResidualEnergyDeviation).

Covers all verified real failure modes from the EGM critical review:
* V1: Exact switch-step cancellation via unified (B_0, B_1) residual equation.
* V2: Unpaired-run identifiability (with within-run context switches) + multi-context column-order
      invariance + explicit error on mismatched IDs.
* V3: Missingness robustness (S6 25% MAR & burst) without crashing or overfitting.
* V4: 3-mode nonlinear categorical dummy encoding (no forced linear progression).
* V5: Prefix contamination robustness (spikes & single stuck sensor) + BaselineDiagnostics.
* V6: Standalone ResidualEnergyDeviation catching affine variance inflation & residual bias.
"""

from __future__ import annotations

import numpy as np
import pytest

from tsi.bootstrap.wiring import (
    c0_clean,
    c1_clean,
    make_runner,
    make_simulator,
    s1_relation_change,
    s2_regime_changes,
    s6_missingness,
)
from tsi.modules.detection.baselines import (
    ResidualEnergyConfig,
    ResidualEnergyDeviation,
    StaticVarxDeviation,
    VarxConfig,
    estimate_exogenous_shift,
)
from tsi.modules.evaluation.contracts import ExperimentSettings
from tsi.modules.simulation.contracts import (
    ContextSpec,
    ContextSwitchSpec,
    ModeSpec,
    ObservationFaultSpec,
    RelationSpec,
    ScenarioSpec,
    SpikeSpec,
)
from tsi.shared.domain.model import Channel, ChannelRole, ObservationBatch, ValueType

SIM = make_simulator()
RUNNER = make_runner()
SETTINGS = ExperimentSettings()


class TestM2xExactSwitchAndIdentifiability:
    def test_exact_b0_b1_cancels_abrupt_switch_spike_on_pure_mean_shift(self) -> None:
        """V1: With B_0 = B and B_1 = -A B, an abrupt +2.0 sigma shift causes no switch spike."""
        fit_runs = [
            SIM.generate(spec)
            for s in range(951, 956)
            for spec in (c0_clean(s, mean_shift=2.0), c1_clean(s, mean_shift=2.0))
        ]
        ref = estimate_exogenous_shift([r.observations for r in fit_runs], fit_runs[0].channels)
        spec = s2_regime_changes(701, base_rho=0.8, mode1_rho=0.8, mean_shift=2.0)
        run = SIM.generate(spec)
        sw0 = SIM.ground_truth(spec).regime_changes[0].step

        det = StaticVarxDeviation(VarxConfig(), channels=run.channels, exogenous_shift=ref)
        det.update(run.observations)
        sigs = run.observations.values[:, :8]
        ctxs = run.observations.values[:, 8:9]
        res = det._residuals(sigs, ctxs)
        steady_std = float(np.std(res[500 : sw0 - 10]))

        # Switch-step mean residual across all 8 channels stays near 0 (was +1.624 before fix).
        assert abs(float(res[sw0 - 1].mean())) < 0.5 * steady_std

    def test_estimate_exogenous_shift_is_accurate_on_unpaired_switch_runs(self) -> None:
        """V2: Within-run centering identifies B on independent runs with random means."""
        switch_runs = [SIM.generate(s2_regime_changes(s, mean_shift=1.5)) for s in range(951, 956)]
        ref = estimate_exogenous_shift(
            [r.observations for r in switch_runs], switch_runs[0].channels
        )
        assert ref.betas.shape == (8, 1)
        # Verify scaled B matches ~1.5 * true scale on a brand-new unseen seed.
        test_run = SIM.generate(s2_regime_changes(701, base_rho=0.8, mode1_rho=0.8, mean_shift=1.5))
        det = StaticVarxDeviation(VarxConfig(), channels=test_run.channels, exogenous_shift=ref)
        det.update(test_run.observations)
        res = det._residuals(
            test_run.observations.values[:, :8], test_run.observations.values[:, 8:9]
        )
        sw0 = (
            SIM.ground_truth(s2_regime_changes(701, base_rho=0.8, mode1_rho=0.8, mean_shift=1.5))
            .regime_changes[0]
            .step
        )
        assert abs(float(res[sw0 - 1].mean())) < 0.4

    def test_multi_context_column_reordering_is_invariant_and_missing_id_raises(self) -> None:
        """V2b: ExogenousShiftReference tracks context_ids so column swaps do not corrupt B."""
        rng = np.random.default_rng(11)
        n = 1200
        u1 = (np.arange(n) >= 600).astype(np.float64)
        u2 = rng.standard_normal(n)
        s0 = 2.0 * u1 - 1.5 * u2 + 0.3 * rng.standard_normal(n)
        s1 = -1.0 * u1 + 0.8 * u2 + 0.3 * rng.standard_normal(n)
        times = np.datetime64("2026-01-01T00:00:00", "ns") + np.arange(n) * np.timedelta64(60, "s")
        status = np.zeros((n, 4), dtype=np.uint8)
        ch_a = (
            Channel("s0", "e0", ValueType.NUMERIC),
            Channel("s1", "e1", ValueType.NUMERIC),
            Channel("u1", "c1", ValueType.CATEGORICAL, ChannelRole.CONTEXT),
            Channel("u2", "c2", ValueType.NUMERIC, ChannelRole.CONTEXT),
        )
        batch_a = ObservationBatch(
            ("s0", "s1", "u1", "u2"), times, np.column_stack([s0, s1, u1, u2]), status
        )
        ref = estimate_exogenous_shift([batch_a], ch_a)

        # Swap context columns u2, u1 and signal columns s1, s0.
        ch_b = (ch_a[1], ch_a[0], ch_a[3], ch_a[2])
        batch_b = ObservationBatch(
            ("s1", "s0", "u2", "u1"), times, np.column_stack([s1, s0, u2, u1]), status
        )
        al_a = StaticVarxDeviation(
            VarxConfig(train_rows=300), channels=ch_a, exogenous_shift=ref
        ).update(batch_a)
        al_b = StaticVarxDeviation(
            VarxConfig(train_rows=300), channels=ch_b, exogenous_shift=ref
        ).update(batch_b)
        sig_a = {(a.step, frozenset(a.channels)): round(a.score, 8) for a in al_a}
        sig_b = {(a.step, frozenset(a.channels)): round(a.score, 8) for a in al_b}
        assert sig_a == sig_b

        # Unknown channel ID raises clearly instead of silently zeroing B.
        bad_ch = (
            Channel("unknown", "e0", ValueType.NUMERIC),
            ch_a[1],
            ch_a[2],
            ch_a[3],
        )
        bad_batch = ObservationBatch(("unknown", "s1", "u1", "u2"), times, batch_a.values, status)
        with pytest.raises(ValueError, match="missing signal channels"):
            StaticVarxDeviation(
                VarxConfig(train_rows=300), channels=bad_ch, exogenous_shift=ref
            ).update(bad_batch)


class TestM2xMissingnessCategoricalAndContamination:
    @pytest.mark.parametrize(("rate", "burst"), [(0.25, 1), (0.25, 10)])
    def test_m2x_survives_25pct_missingness_and_detects_faults(
        self, rate: float, burst: int
    ) -> None:
        """V3: NaN-tolerant VARX survives S6 25% MAR & burst missingness without crashing."""
        spec = s6_missingness(701, missing_rate=rate, burst_length=burst)
        res = RUNNER.run(
            spec, [lambda ch: StaticVarxDeviation(VarxConfig(), channels=ch)], SETTINGS
        )
        assert res.results[0].strict.recall is not None
        assert res.results[0].strict.recall >= 0.5

    def test_categorical_dummy_encoding_handles_three_nonlinear_modes(self) -> None:
        """V4: 3 modes with mean shifts (0.0, 2.0, 0.5) have ~0 residual mean in every mode."""
        modes3 = (
            ModeSpec(relations=(RelationSpec(a=0, b=1, rho=0.8),), mean_shift=0.0),
            ModeSpec(relations=(RelationSpec(a=0, b=1, rho=0.8),), mean_shift=2.0),
            ModeSpec(relations=(RelationSpec(a=0, b=1, rho=0.8),), mean_shift=0.5),
        )
        spec3 = ScenarioSpec(
            name="3mode-nonlinear",
            seed=701,
            n_entities=4,
            n_steps=2000,
            seasonal_amplitude=0.0,
            context=ContextSpec(
                modes=modes3,
                switches=(
                    ContextSwitchSpec(step=500, mode=1),
                    ContextSwitchSpec(step=1000, mode=2),
                ),
            ),
        )
        run3 = SIM.generate(spec3)
        det = StaticVarxDeviation(VarxConfig(train_rows=1400), channels=run3.channels)
        det.update(run3.observations)
        res = det._residuals(run3.observations.values[:, :4], run3.observations.values[:, 4:5])
        assert abs(float(res[100:450].mean())) < 0.08
        assert abs(float(res[550:950].mean())) < 0.08
        assert abs(float(res[1050:1950].mean())) < 0.08

    def test_robust_fit_resists_prefix_spikes_and_survives_single_stuck_sensor(self) -> None:
        """V5: 5 large spikes in [0, 500) must not break _ref_corr; 1 stuck sensor must survive."""
        base = s1_relation_change(701)
        spikes = tuple(SpikeSpec(entity=0, step=100 + 20 * k, magnitude=15.0) for k in range(5))
        run_clean = SIM.generate(base)
        run_spiky = SIM.generate(base.model_copy(update={"spikes": spikes}))

        d_clean = StaticVarxDeviation(VarxConfig(robust=True), channels=run_clean.channels)
        d_spiky = StaticVarxDeviation(VarxConfig(robust=True), channels=run_spiky.channels)
        d_unrob = StaticVarxDeviation(VarxConfig(robust=False), channels=run_spiky.channels)
        d_clean.update(run_clean.observations)
        d_spiky.update(run_spiky.observations)
        d_unrob.update(run_spiky.observations)

        assert d_clean._ref_corr is not None
        assert d_spiky._ref_corr is not None
        assert d_unrob._ref_corr is not None
        # Robust fit stays close to clean ref_corr (~0.78), whereas unrobust OLS collapses to ~0.28.
        err_robust = abs(d_spiky._ref_corr[0, 1] - d_clean._ref_corr[0, 1])
        err_unrob = abs(d_unrob._ref_corr[0, 1] - d_clean._ref_corr[0, 1])
        assert err_robust < 0.15
        assert err_robust < 0.5 * err_unrob

        # Single stuck sensor during [0, 500) does not crash and surfaces a diagnostic warning.
        spec_stuck = base.model_copy(
            update={
                "observation_faults": (
                    ObservationFaultSpec(entity=0, kind="stuck", start_step=0, end_step=500),
                )
            }
        )
        run_stuck = SIM.generate(spec_stuck)
        d_stuck = StaticVarxDeviation(VarxConfig(), channels=run_stuck.channels)
        alarms = d_stuck.update(run_stuck.observations)
        assert alarms
        assert d_stuck.training_diagnostics is not None
        assert "e0.value" in d_stuck.training_diagnostics.constant_signals
        assert any("stuck" in w for w in d_stuck.training_diagnostics.warnings)


class TestResidualEnergyComparator:
    def test_m2e_catches_variance_inflation_where_correlation_is_blind(self) -> None:
        """V6: 3x noise scaling preserves correlation (M2X blind) while M2e detects it."""
        rng = np.random.default_rng(77)
        n = 1500
        eps = rng.standard_normal((n, 4))
        eps[:, 1] = 0.8 * eps[:, 0] + np.sqrt(1 - 0.64) * eps[:, 1]
        eps[900:, 0] *= 3.0
        eps[900:, 1] *= 3.0  # identical scaling preserves correlation 0.8 exactly!
        x = np.zeros((n, 4))
        for t in range(1, n):
            x[t] = 0.7 * x[t - 1] + np.sqrt(1 - 0.49) * eps[t]
        times = np.datetime64("2026-01-01T00:00:00", "ns") + np.arange(n) * np.timedelta64(60, "s")
        ids = ("e0.value", "e1.value", "e2.value", "e3.value")
        channels = tuple(Channel(cid, f"e{i}", ValueType.NUMERIC) for i, cid in enumerate(ids))
        batch = ObservationBatch(ids, times, x, np.zeros((n, 4), dtype=np.uint8))

        m2x_alarms = StaticVarxDeviation(VarxConfig(), channels=channels).update(batch)
        m2e_alarms = ResidualEnergyDeviation(ResidualEnergyConfig(), channels=channels).update(
            batch
        )

        # Correlation on (e0, e1) stays 0.8 -> low score in M2X.
        m2x_after = max(
            (
                a.score
                for a in m2x_alarms
                if a.channels == ("e0.value", "e1.value") and a.step >= 950
            ),
            default=0.0,
        )
        # M2e standardized RMS jumps to ~3.0 on e0 and e1.
        m2e_after_e0 = max(
            (a.score for a in m2e_alarms if a.channels == ("e0.value",) and a.step >= 950),
            default=0.0,
        )
        m2e_before_e0 = max(
            (a.score for a in m2e_alarms if a.channels == ("e0.value",) and a.step < 900),
            default=0.0,
        )
        assert m2x_after < 0.25
        assert m2e_after_e0 > 2.3
        assert m2e_after_e0 > 1.5 * max(m2e_before_e0, 1.0)

    def test_m2e_is_chunk_invariant_and_role_aware(self) -> None:
        run = SIM.generate(s2_regime_changes(701, n_steps=2000))
        whole = ResidualEnergyDeviation(channels=run.channels).update(run.observations)
        det = ResidualEnergyDeviation(channels=run.channels)
        chunked = []
        for start in range(0, run.observations.n_rows, 73):
            chunked.extend(
                det.update(run.observations.slice(start, min(start + 73, run.observations.n_rows)))
            )
        assert [(a.step, a.channels, round(a.score, 10)) for a in chunked] == [
            (a.step, a.channels, round(a.score, 10)) for a in whole
        ]
        assert all("ctx.mode" not in a.channels for a in whole)
