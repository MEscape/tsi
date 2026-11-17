"""End-to-end tests of the runner and the leakage checks on simulated scenarios."""

from __future__ import annotations

import json
from collections.abc import Sequence

import numpy as np
import pytest

from tsi.bootstrap.wiring import baseline_factories, make_runner, make_simulator
from tsi.modules.detection.contracts import Detector
from tsi.modules.evaluation.application.leakage import (
    identifier_invariance,
    metadata_is_label_free,
)
from tsi.modules.evaluation.application.runner import config_hash
from tsi.modules.evaluation.contracts import ExperimentSettings, RunManifest
from tsi.modules.simulation.application.scenarios import (
    c0_clean,
    s0_value_anomalies,
    s1_relation_change,
    s2_regime_changes,
    s3a_faults_in_stable_regimes,
)
from tsi.shared.domain.model import Channel

FACTORIES = baseline_factories()
SETTINGS = ExperimentSettings()
RUNNER = make_runner()


def result_for(run_result, name: str):  # type: ignore[no-untyped-def]
    detector_id = FACTORIES[name](()).detector_id
    return next(r for r in run_result.results if r.detector_id == detector_id)


class TestRunner:
    def test_only_the_residual_correlation_detector_finds_every_change_in_s1(self) -> None:
        """Measured on this seed: at an equal false-alarm rate the marginal detector (M0) and the
        lagged-coefficient detector (M2) find nothing, the rolling correlation (M1) some, and the
        residual-correlation detector (M2r) all. Whole-experiment numbers are in
        docs/experiments/results_e0_e1.md."""
        run = RUNNER.run(s1_relation_change(1), list(FACTORIES.values()), SETTINGS)

        assert run.n_true_events == 2
        by_name = {name: result_for(run, name) for name in FACTORIES}
        assert by_name["m0"].lenient.recall == 0.0
        assert by_name["m2"].strict.recall == 0.0
        assert by_name["m1"].strict.recall == 0.5
        assert by_name["m2r"].strict.recall == 1.0
        assert by_name["m2r"].strict.far_per_1000 <= SETTINGS.target_far_per_1000

    def test_m0_finds_value_anomalies_in_s0(self) -> None:
        run = RUNNER.run(s0_value_anomalies(1), [FACTORIES["m0"]], SETTINGS)

        only = run.results[0]
        assert only.strict.n_events == 14
        assert only.strict.recall is not None
        assert only.strict.recall >= 0.6
        assert only.strict.far_per_1000 <= SETTINGS.target_far_per_1000

    def test_every_operating_point_respects_the_target_false_alarm_rate(self) -> None:
        run = RUNNER.run(s1_relation_change(2), list(FACTORIES.values()), SETTINGS)

        for result in run.results:
            assert result.strict.far_per_1000 <= SETTINGS.target_far_per_1000
            assert result.lenient.far_per_1000 <= SETTINGS.target_far_per_1000

    def test_results_are_reproducible(self) -> None:
        first = RUNNER.run(s1_relation_change(3), [FACTORIES["m1"]], SETTINGS)
        second = RUNNER.run(s1_relation_change(3), [FACTORIES["m1"]], SETTINGS)

        assert first == second

    def test_the_result_is_traceable_and_serialisable(self) -> None:
        spec = s1_relation_change(4)
        run = RUNNER.run(spec, [FACTORIES["m0"]], SETTINGS)
        manifest = RunManifest(
            protocol_version=SETTINGS.protocol_version,
            code_revision="test",
            lock_hash="test",
            settings=SETTINGS,
            runs=(run,),
        )

        decoded = json.loads(manifest.model_dump_json())

        assert decoded["runs"][0]["seed"] == 4
        assert decoded["runs"][0]["scenario_hash"] == make_simulator().generate(spec).scenario_hash
        assert len(decoded["runs"][0]["results"][0]["config_hash"]) == 64

    def test_regime_changes_are_counted_and_scored_as_false_alarm_opportunities(self) -> None:
        run = RUNNER.run(s2_regime_changes(1), list(FACTORIES.values()), SETTINGS)

        assert (run.n_true_events, run.n_regime_changes) == (0, 3)
        assert all(r.strict.far_rc is not None for r in run.results)
        assert all(r.strict.recall is None for r in run.results)  # no faults to find in S2

    def test_scenarios_without_regimes_report_no_regime_metric(self) -> None:
        run = RUNNER.run(s1_relation_change(1), [FACTORIES["m1"]], SETTINGS)

        assert run.n_regime_changes == 0
        assert run.results[0].strict.far_rc is None

    def test_the_config_hash_follows_the_configuration(self) -> None:
        from tsi.modules.detection.baselines import ChannelZScore, ZScoreConfig

        assert config_hash(ChannelZScore()) == config_hash(ChannelZScore())
        assert config_hash(ChannelZScore()) != config_hash(
            ChannelZScore(ZScoreConfig(report_threshold=4.0))
        )

    def test_the_chunk_size_does_not_change_the_result(self) -> None:
        small = ExperimentSettings(chunk_rows=7)

        assert RUNNER.run(s1_relation_change(5), [FACTORIES["m2r"]], small) == RUNNER.run(
            s1_relation_change(5), [FACTORIES["m2r"]], SETTINGS
        )


class TestLeakageChecks:
    @pytest.mark.parametrize("name", list(FACTORIES))
    def test_detectors_are_invariant_to_identifiers_and_column_order(self, name: str) -> None:
        run = make_simulator().generate(s1_relation_change(1, n_steps=2000))

        assert identifier_invariance(FACTORIES[name], run, seed=11) == []

    def test_the_check_catches_a_detector_that_reads_identifiers(self) -> None:
        class Peeking:
            """Alarms on the channel whose name sorts first: reads meaning out of identifiers."""

            def __init__(self, channels: Sequence[Channel] = ()) -> None:
                self._inner = FACTORIES["m0"](channels)

            @property
            def detector_id(self) -> str:
                return "peeking"

            def config(self) -> dict[str, object]:
                return {}

            def update(self, batch):  # type: ignore[no-untyped-def]
                alarms = self._inner.update(batch)
                first = min(batch.channel_ids)
                return [a for a in alarms if a.channels == (first,)]

        run = make_simulator().generate(s0_value_anomalies(1))
        factory: type[Detector] = Peeking

        assert identifier_invariance(factory, run, seed=3) != []

    def test_simulated_metadata_carries_no_label_information(self) -> None:
        simulator = make_simulator()

        for spec in (s0_value_anomalies(1), s1_relation_change(1)):
            assert metadata_is_label_free(simulator.generate(spec))


class TestCalibratedOperatingPoint:
    """Thresholds fixed on clean runs, applied unchanged (protocol amendment A5b).

    The seeds here (901+ for calibration, 701+ for evaluation) lie outside the registered ranges
    (101 to 110 and 1 to 30), so the tests do not touch the pre-registered experiments."""

    CAL_SEEDS = (901, 902)

    @pytest.fixture(scope="class")
    def thresholds(self) -> dict[str, float]:
        return RUNNER.calibrate(
            [c0_clean(s) for s in self.CAL_SEEDS], list(FACTORIES.values()), SETTINGS
        )

    def test_one_threshold_per_detector(self, thresholds: dict[str, float]) -> None:
        assert set(thresholds) == {FACTORIES[n](()).detector_id for n in FACTORIES}
        assert all(0.0 < t < float("inf") for t in thresholds.values())

    def test_the_calibration_scenarios_must_be_clean(self) -> None:
        with pytest.raises(ValueError, match="must be clean"):
            RUNNER.calibrate([s1_relation_change(901)], [FACTORIES["m1"]], SETTINGS)
        with pytest.raises(ValueError, match="must be clean"):
            RUNNER.calibrate([s2_regime_changes(901)], [FACTORIES["m1"]], SETTINGS)

    def test_the_calibrated_threshold_keeps_false_alarms_near_target_on_a_new_clean_run(
        self, thresholds: dict[str, float]
    ) -> None:
        run = RUNNER.run_calibrated(c0_clean(903), list(FACTORIES.values()), thresholds, SETTINGS)

        assert run.n_true_events == 0
        assert all(r.strict.far_per_1000 <= 3 * SETTINGS.target_far_per_1000 for r in run.results)

    def test_a_calibrated_run_applies_the_fixed_threshold_and_says_so(
        self, thresholds: dict[str, float]
    ) -> None:
        run = RUNNER.run_calibrated(
            s1_relation_change(701), list(FACTORIES.values()), thresholds, SETTINGS
        )

        assert run.operating_point == "calibrated"
        for result in run.results:
            assert result.strict.threshold == pytest.approx(thresholds[result.detector_id])
            assert result.lenient.threshold == pytest.approx(thresholds[result.detector_id])
        assert RUNNER.run(s1_relation_change(701), [FACTORIES["m1"]], SETTINGS).operating_point == (
            "oracle_matched_far"
        )

    def test_a_static_detector_pays_for_regime_changes_with_false_alarms(
        self, thresholds: dict[str, float]
    ) -> None:
        """The property that makes RQ1 testable: at a deployable threshold, the static
        residual-correlation detector (M2r) raises many false episodes after legitimate regime
        changes, yet still finds the (smaller than the regime gap) faults."""
        m2r = FACTORIES["m2r"](()).detector_id
        far_rc, found, events = [], 0, 0
        for seed in (701, 702, 703):
            quiet = RUNNER.run_calibrated(
                s2_regime_changes(seed), [FACTORIES["m2r"]], thresholds, SETTINGS
            )
            far_rc.append(quiet.results[0].strict.far_rc)
            faulty = RUNNER.run_calibrated(
                s3a_faults_in_stable_regimes(seed), [FACTORIES["m2r"]], thresholds, SETTINGS
            )
            found += faulty.results[0].strict.n_detected
            events += faulty.results[0].strict.n_events
            assert faulty.results[0].detector_id == m2r
        assert float(np.mean([v for v in far_rc if v is not None])) > 1.0
        assert found == events
