"""Behavioural and contract tests of the baseline detectors M0, M1, M2 and M2r."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import replace

import numpy as np
import pytest

from tsi.bootstrap.wiring import baseline_factories
from tsi.modules.detection.baselines import (
    ChannelZScore,
    RollingCorrelationChange,
    StaticVarConfig,
    StaticVarDeviation,
)
from tsi.modules.detection.baselines._base import StreamingDetector
from tsi.modules.detection.contracts import Alarm, Detector
from tsi.modules.simulation.application.scenarios import (
    s0_value_anomalies,
    s1_relation_change,
    s2_regime_changes,
)
from tsi.modules.simulation.application.simulator import Simulator
from tsi.modules.simulation.contracts.ground_truth import GroundTruth
from tsi.shared.domain.model import (
    Channel,
    ChannelRole,
    ObservationBatch,
    ObservationStatus,
    ValueType,
)

SIM = Simulator()

FACTORIES: dict[str, Callable[[], Detector]] = {
    "m0": ChannelZScore,
    "m1": RollingCorrelationChange,
    "m2": StaticVarDeviation,
    "m2r": lambda: StaticVarDeviation(StaticVarConfig(variant="residual")),
}


def s1_batch(seed: int = 1, n_steps: int = 2000) -> ObservationBatch:
    return SIM.generate(s1_relation_change(seed, n_steps=n_steps)).observations


def chunked(detector: Detector, batch: ObservationBatch, size: int) -> list[Alarm]:
    alarms: list[Alarm] = []
    for start in range(0, batch.n_rows, size):
        alarms.extend(detector.update(batch.slice(start, min(start + size, batch.n_rows))))
    return alarms


def key(alarms: list[Alarm]) -> list[tuple[int, str, tuple[str, ...], float]]:
    return [(a.step, a.kind, a.channels, round(a.score, 12)) for a in alarms]


@pytest.mark.parametrize("name", FACTORIES)
class TestDetectorContract:
    def test_the_output_does_not_depend_on_how_the_stream_is_cut(self, name: str) -> None:
        batch = s1_batch()
        whole = key(FACTORIES[name]().update(batch))

        for size in (1, 7, 333):
            assert key(chunked(FACTORIES[name](), batch, size)) == whole

    def test_there_is_no_look_ahead(self, name: str) -> None:
        """Alarms for the first rows are the same whether or not later rows exist."""
        batch = s1_batch()
        prefix = batch.slice(0, 1200)

        short = key(FACTORIES[name]().update(prefix))
        long = [row for row in key(FACTORIES[name]().update(batch)) if row[0] < 1200]

        assert short == long

    def test_alarms_are_well_formed_and_in_time_order(self, name: str) -> None:
        batch = s1_batch()
        alarms = FACTORIES[name]().update(batch)

        assert alarms, "the detector should report something on this data"
        steps = [a.step for a in alarms]
        assert steps == sorted(steps)
        assert all(a.detector_id == FACTORIES[name]().detector_id for a in alarms)
        assert all(len(set(a.channels)) == len(a.channels) for a in alarms)
        assert all(set(a.channels) <= set(batch.channel_ids) for a in alarms)
        assert all(a.time.tzinfo is not None and a.score > 0 for a in alarms)

    def test_changing_the_channels_midway_is_rejected(self, name: str) -> None:
        batch = s1_batch(n_steps=600)
        detector = FACTORIES[name]()
        detector.update(batch.slice(0, 300))
        other = ObservationBatch(
            tuple(f"x{i}" for i in range(batch.n_channels)),
            batch.times[300:],
            batch.values[300:],
            batch.status[300:],
        )

        with pytest.raises(ValueError, match="channels"):
            detector.update(other)

    def test_the_configuration_is_json_serialisable_and_names_the_detector(self, name: str) -> None:
        detector = FACTORIES[name]()

        described = json.loads(json.dumps(detector.config()))

        assert described["detector"] == detector.detector_id

    def test_missing_values_do_not_crash_the_detector(self, name: str) -> None:
        batch = s1_batch()
        values = batch.values.copy()
        status = batch.status.copy()
        rng = np.random.default_rng(0)
        holes = rng.random(values.shape) < 0.05
        values[holes] = np.nan
        status[holes] = ObservationStatus.MISSING
        gappy = ObservationBatch(batch.channel_ids, batch.times, values, status)

        alarms = FACTORIES[name]().update(gappy)

        assert all(np.isfinite(a.score) for a in alarms)


def max_score(alarms: list[Alarm], pair: tuple[str, str], start: int, stop: int) -> float:
    return max(
        (a.score for a in alarms if a.channels == pair and start <= a.step < stop), default=0.0
    )


def pairs(truth: GroundTruth) -> list[tuple[tuple[str, str], int]]:
    return [
        ((f"{f.entity_a}.value", f"{f.entity_b}.value"), f.start_step)
        for f in truth.relation_faults
    ]


class TestBehaviourOnTheScenarios:
    def test_m0_finds_the_injected_spikes(self) -> None:
        found = total = 0
        for seed in (1, 2, 3):
            spec = s0_value_anomalies(seed)
            alarms = ChannelZScore().update(SIM.generate(spec).observations)
            seen = {(a.step, a.channels) for a in alarms}
            for anomaly in SIM.ground_truth(spec).value_anomalies:
                if anomaly.kind == "spike":
                    total += 1
                    found += (anomaly.start_step, (anomaly.channel_id,)) in seen
        assert found / total >= 0.9

    def test_m0_scores_a_spike_close_to_its_size_in_standard_deviations(self) -> None:
        """The score is a z-score, so a spike of k standard deviations scores about k."""
        ratios: list[float] = []
        for seed in (1, 2, 3):
            spec = s0_value_anomalies(seed)
            alarms = ChannelZScore().update(SIM.generate(spec).observations)
            by_position = {(a.step, a.channels): a.score for a in alarms}
            for anomaly in SIM.ground_truth(spec).value_anomalies:
                position = (anomaly.start_step, (anomaly.channel_id,))
                if anomaly.kind == "spike" and position in by_position:
                    ratios.append(by_position[position] / abs(anomaly.magnitude))
        assert len(ratios) >= 25
        assert 0.75 < float(np.median(ratios)) < 1.25

    @pytest.mark.parametrize("seed", [1, 2, 3])
    def test_m0_is_blind_to_the_relation_change_in_s1(self, seed: int) -> None:
        """Its alarms are rare and not concentrated on the changed pairs after the change."""
        spec = s1_relation_change(seed)
        run, truth = SIM.generate(spec), SIM.ground_truth(spec)
        alarms = ChannelZScore().update(run.observations)

        for fault in truth.relation_faults:
            channels = {f"{fault.entity_a}.value", f"{fault.entity_b}.value"}
            window = [
                a
                for a in alarms
                if fault.start_step <= a.step < fault.start_step + 200 and a.channels[0] in channels
            ]
            assert len(window) <= 3  # a few chance exceedances at most

    @pytest.mark.parametrize("seed", [1, 2, 3])
    def test_m1_sees_the_relation_change(self, seed: int) -> None:
        spec = s1_relation_change(seed)
        truth = SIM.ground_truth(spec)
        alarms = RollingCorrelationChange().update(SIM.generate(spec).observations)

        for pair, start in pairs(truth):
            after = max_score(alarms, pair, start, start + 200)
            before = max_score(alarms, pair, 700, start)
            assert after > 0.6
            assert after > 2 * before

    @pytest.mark.parametrize("seed", [1, 2, 3])
    def test_m2_residual_variant_sees_the_relation_change(self, seed: int) -> None:
        spec = s1_relation_change(seed)
        truth = SIM.ground_truth(spec)
        alarms = StaticVarDeviation(StaticVarConfig(variant="residual")).update(
            SIM.generate(spec).observations
        )
        changed = {pair for pair, _ in pairs(truth)}

        for pair, start in pairs(truth):
            assert max_score(alarms, pair, start, start + 200) > 0.5
        others = [a.score for a in alarms if a.channels not in changed and a.step > 700]
        assert max(others, default=0.0) < 0.5

    @pytest.mark.parametrize("seed", [1, 2, 3])
    def test_the_lagged_coefficient_variant_is_blind_to_contemporaneous_coupling(
        self, seed: int
    ) -> None:
        """S1 couples channels instantaneously. Conditioned on its own past, a channel's lagged
        dependence on its partner is zero before and after the change, so a detector built on
        lagged coefficients has nothing to see. Documented in ADR-0012."""
        spec = s1_relation_change(seed)
        truth = SIM.ground_truth(spec)
        alarms = StaticVarDeviation().update(SIM.generate(spec).observations)

        for pair, start in pairs(truth):
            after = max_score(alarms, pair, start, start + 200)
            before = max_score(alarms, pair, 700, start)
            assert after < 1.5 * before


class Recorder(StreamingDetector):
    """A minimal detector that records what it is given and alarms on the *second* signal."""

    def __init__(self, channels: Sequence[Channel]) -> None:
        super().__init__("recorder", channels)
        self.rows: list[list[float]] = []
        self.contexts: list[list[float]] = []
        self.n_signals = -1

    def config(self) -> dict[str, object]:
        return {"detector": self.detector_id}

    def _on_start(self, n_channels: int) -> None:
        self.n_signals = n_channels

    def _process_row(self, step, row, context):  # type: ignore[no-untyped-def]
        self.rows.append(row.tolist())
        self.contexts.append(context.tolist())
        return [("channel", (1,), 1.0)] if step == 0 else []


class TestChannelRoles:
    def stream(self) -> tuple[ObservationBatch, list[Channel]]:
        # Column order: a, ctx, b, c  (the context sits in the middle on purpose).
        ids = ("a", "ctx", "b", "c")
        values = np.arange(12, dtype=np.float64).reshape(3, 4)
        batch = ObservationBatch(
            ids,
            np.datetime64("2026-01-01T00:00:00", "ns") + np.arange(3) * np.timedelta64(1, "s"),
            values,
            np.zeros((3, 4), dtype=np.uint8),
        )
        roles = {"a": ChannelRole.SIGNAL, "ctx": ChannelRole.CONTEXT}
        channels = [
            Channel(i, f"e-{i}", ValueType.NUMERIC, role=roles.get(i, ChannelRole.SIGNAL))
            for i in ids
        ]
        return batch, channels

    def test_signal_and_context_columns_are_split_by_declared_role(self) -> None:
        batch, channels = self.stream()
        detector = Recorder(channels)

        detector.update(batch)

        assert detector.n_signals == 3
        assert detector.rows[0] == [0.0, 2.0, 3.0]  # a, b, c
        assert detector.contexts[0] == [1.0]  # ctx
        assert detector.contexts[2] == [9.0]

    def test_alarm_indices_refer_to_signals_and_are_mapped_to_the_right_ids(self) -> None:
        batch, channels = self.stream()

        alarms = Recorder(channels).update(batch)

        assert [a.channels for a in alarms] == [("b",)]  # second *signal*, not second column

    def test_undeclared_channels_count_as_signals(self) -> None:
        batch, _ = self.stream()
        detector = Recorder([])

        detector.update(batch)

        assert detector.n_signals == 4
        assert detector.contexts[0] == []

    def test_a_stream_without_signals_is_rejected(self) -> None:
        batch, channels = self.stream()
        only_context = [replace(c, role=ChannelRole.CONTEXT) for c in channels]

        with pytest.raises(ValueError, match="signal channel"):
            Recorder(only_context).update(batch)

    @pytest.mark.parametrize("name", list(FACTORIES))
    def test_baselines_never_name_a_context_channel_in_an_alarm(self, name: str) -> None:
        spec = s2_regime_changes(1)
        run = SIM.generate(spec)
        factory = baseline_factories()[name]

        alarms = factory(run.channels).update(run.observations)

        assert alarms
        assert all("ctx.mode" not in a.channels for a in alarms)

    @pytest.mark.parametrize("name", list(FACTORIES))
    def test_a_declared_context_channel_does_not_change_what_the_baselines_report(
        self, name: str
    ) -> None:
        batch = s1_batch()
        factory = baseline_factories()[name]
        plain_channels = [Channel(c, c, ValueType.NUMERIC) for c in batch.channel_ids]
        rng = np.random.default_rng(0)
        extra = ObservationBatch(
            (*batch.channel_ids, "ctx"),
            batch.times,
            np.column_stack([batch.values, rng.integers(0, 3, batch.n_rows).astype(float)]),
            np.zeros((batch.n_rows, batch.n_channels + 1), dtype=np.uint8),
        )
        with_ctx = [
            *plain_channels,
            Channel("ctx", "ctx", ValueType.CATEGORICAL, ChannelRole.CONTEXT),
        ]

        without = key(factory(plain_channels).update(batch))
        with_context = key(factory(with_ctx).update(extra))

        assert with_context == without
