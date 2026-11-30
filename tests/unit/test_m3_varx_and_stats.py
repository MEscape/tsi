"""Tests for paired bootstrap statistics, VARX comparator (D-03), and M3 candidate (D-02)."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pytest

from tsi.modules.detection.baselines import (
    StaticVarxDeviation,
    VarxConfig,
    estimate_exogenous_shift,
)
from tsi.modules.detection.candidates import (
    ModeConditionedRelationDetector,
    ModeRelationConfig,
    fit_mode_references,
)
from tsi.modules.detection.contracts import Detector
from tsi.modules.evaluation.application.leakage import identifier_invariance
from tsi.modules.evaluation.application.runner import ExperimentRunner
from tsi.modules.evaluation.application.stats import (
    bootstrap_ci,
    paired_difference_ci,
    pooled_ratio_ci,
)
from tsi.modules.evaluation.contracts import ExperimentSettings
from tsi.modules.simulation.application.scenarios import (
    c0_clean,
    c1_clean,
    s2_regime_changes,
    s3a_faults_in_stable_regimes,
    s3b_fault_at_regime_change,
)
from tsi.modules.simulation.application.simulator import Simulator
from tsi.shared.domain.model import Channel

SIM = Simulator()
RUNNER = ExperimentRunner(generator=SIM, truth=SIM)
SETTINGS = ExperimentSettings()


class TestBootstrapStats:
    def test_bootstrap_ci_brackets_mean(self) -> None:
        summary = bootstrap_ci([1.0, 2.0, 3.0, 4.0, 5.0])
        assert summary.mean == pytest.approx(3.0)
        assert summary.ci_low < summary.mean < summary.ci_high
        assert summary.n == 5

    def test_paired_difference_ci_detects_consistent_improvement(self) -> None:
        a = [0.8, 0.9, 0.85, 0.95, 0.88]
        b = [0.4, 0.45, 0.42, 0.5, 0.44]
        diff = paired_difference_ci(a, b)
        assert diff.mean > 0.3
        assert diff.ci_low > 0.0

    def test_pooled_ratio_ci_computes_exact_pooled_ratio(self) -> None:
        summary = pooled_ratio_ci([1, 2, 2, 1], [2, 2, 2, 2])
        assert summary.mean == pytest.approx(0.75)
        assert 0.5 <= summary.ci_low <= summary.mean <= summary.ci_high <= 1.0

    def test_rejects_empty_or_mismatched_inputs(self) -> None:
        with pytest.raises(ValueError, match="empty"):
            bootstrap_ci([])
        with pytest.raises(ValueError, match="equal length"):
            paired_difference_ci([1.0], [1.0, 2.0])
        with pytest.raises(ValueError, match="positive"):
            pooled_ratio_ci([0], [0])


class TestVarxAndM3Contracts:
    @pytest.mark.parametrize("kind", ["varx", "m3_online", "m3_ablation"])
    def test_chunk_invariance_causality_role_awareness_and_id_invariance(self, kind: str) -> None:
        run = SIM.generate(s2_regime_changes(701, n_steps=2000))

        def make(channels: Sequence[Channel]) -> Detector:
            if kind == "varx":
                return StaticVarxDeviation(channels=channels)
            if kind == "m3_online":
                return ModeConditionedRelationDetector(channels=channels)
            return ModeConditionedRelationDetector(
                ModeRelationConfig(use_context=False), channels=channels
            )

        whole = make(run.channels).update(run.observations)
        chunked = []
        d = make(run.channels)
        for start in range(0, run.observations.n_rows, 73):
            chunked.extend(
                d.update(run.observations.slice(start, min(start + 73, run.observations.n_rows)))
            )
        assert [(a.step, a.channels, round(a.score, 10)) for a in chunked] == [
            (a.step, a.channels, round(a.score, 10)) for a in whole
        ]
        # Causality: prefix output equals long output truncated to prefix.
        short = make(run.channels).update(run.observations.slice(0, 1200))
        assert [(a.step, a.channels, round(a.score, 10)) for a in short] == [
            (a.step, a.channels, round(a.score, 10)) for a in whole if a.step < 1200
        ]
        # Role-awareness: never names ctx.mode.
        assert all("ctx.mode" not in a.channels for a in whole)
        # Identifier & column-order invariance.
        assert identifier_invariance(make, run, seed=5) == []

    def test_m3_with_historical_mode_reference_reduces_far_rc_and_detects_s3_faults(self) -> None:
        """Smoke check on non-registered seeds (fit 951..952, cal 901..902, eval 701..702)."""
        fit_runs = [SIM.generate(c0_clean(951)), SIM.generate(c1_clean(951))]
        channels = fit_runs[0].channels
        ref = fit_mode_references([r.observations for r in fit_runs], channels)
        beta = estimate_exogenous_shift([r.observations for r in fit_runs], channels)

        assert set(ref.correlations) == {0, 1}
        assert abs(ref.correlations[0][0, 1] - 0.8) < 0.1
        assert abs(ref.correlations[1][0, 1] - 0.2) < 0.15
        assert np.mean([float(v[0]) for v in beta.values()]) > 0.5

        m3_factory = lambda ch: ModeConditionedRelationDetector(  # noqa: E731
            ModeRelationConfig(), channels=ch, reference=ref
        )
        ablation_factory = lambda ch: ModeConditionedRelationDetector(  # noqa: E731
            ModeRelationConfig(use_context=False), channels=ch, reference=ref
        )
        varx_factory = lambda ch: StaticVarxDeviation(  # noqa: E731
            VarxConfig(), channels=ch, exogenous_shift=beta
        )

        th_m3 = RUNNER.calibrate(
            [c0_clean(901), c1_clean(901), c0_clean(902), c1_clean(902)], [m3_factory], SETTINGS
        )
        th_static = RUNNER.calibrate(
            [c0_clean(901), c0_clean(902)], [ablation_factory, varx_factory], SETTINGS
        )
        thresholds = {**th_m3, **th_static}

        s2 = RUNNER.run_calibrated(
            s2_regime_changes(701),
            [m3_factory, ablation_factory, varx_factory],
            thresholds,
            SETTINGS,
        )
        by_id = {r.detector_id: r for r in s2.results}
        m3_far_rc = by_id["m3-mode-relation"].strict.far_rc
        abl_far_rc = by_id["m3-ablation-no-context"].strict.far_rc
        assert m3_far_rc is not None
        assert abl_far_rc is not None
        assert m3_far_rc < abl_far_rc

        s3a = RUNNER.run_calibrated(
            s3a_faults_in_stable_regimes(701), [m3_factory], thresholds, SETTINGS
        )
        s3b = RUNNER.run_calibrated(
            s3b_fault_at_regime_change(701), [m3_factory], thresholds, SETTINGS
        )
        assert s3a.results[0].strict.recall is not None
        assert s3a.results[0].strict.recall >= 0.5
        assert s3b.results[0].strict.recall is not None
        assert s3b.results[0].strict.recall >= 0.5
