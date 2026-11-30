"""Runs detectors on a simulated scenario and scores them against the (private) ground truth.

This is the only place where ground truth and detector output meet. Detectors receive observation
batches only and are fed strictly in time order.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from tsi.modules.detection.contracts import Alarm, Detector
from tsi.modules.evaluation.contracts import (
    DetectorResult,
    ExperimentSettings,
    OperatingPoint,
    RunResult,
)
from tsi.modules.evaluation.domain.matching import (
    AlarmRecord,
    AlarmTable,
    Metrics,
    Mode,
    TruthEvent,
    arl0,
    arl1,
    at_matched_far,
    calibrate_threshold,
    compute_metrics,
)
from tsi.modules.simulation.contracts import ObservationRun, ScenarioGenerator, ScenarioSpec
from tsi.modules.simulation.contracts.ground_truth import GroundTruth, GroundTruthProvider
from tsi.shared.domain.model import Channel

#: Builds a detector from the declarations of the channels it will receive.
DetectorFactory = Callable[[Sequence[Channel]], Detector]


def config_hash(detector: Detector) -> str:
    canonical = json.dumps(detector.config(), sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def truth_events(truth: GroundTruth, channel_entity: dict[str, str]) -> list[TruthEvent]:
    events = [
        TruthEvent("relation", frozenset({f.entity_a, f.entity_b}), f.start_step, f.end_step)
        for f in truth.relation_faults
    ]
    events += [
        TruthEvent("value", frozenset({channel_entity[a.channel_id]}), a.start_step, a.end_step)
        for a in truth.value_anomalies
    ]
    return events


def alarm_records(alarms: Sequence[Alarm], channel_entity: dict[str, str]) -> list[AlarmRecord]:
    return [
        AlarmRecord(a.kind, frozenset(channel_entity[c] for c in a.channels), a.step, a.score)
        for a in alarms
    ]


def feed(detector: Detector, run: ObservationRun, chunk_rows: int) -> list[Alarm]:
    """Feed the observations in time order, ``chunk_rows`` rows at a time."""
    batch, alarms = run.observations, []
    for start in range(0, batch.n_rows, chunk_rows):
        alarms.extend(detector.update(batch.slice(start, min(start + chunk_rows, batch.n_rows))))
    return alarms


def _operating_point(
    mode: Mode,
    metrics: Metrics,
    *,
    arl0_steps: float | None = None,
    arl1_steps: float | None = None,
) -> OperatingPoint:
    return OperatingPoint(
        mode=mode,
        threshold=None if math.isinf(metrics.threshold) else metrics.threshold,
        n_events=metrics.n_events,
        n_detected=metrics.n_detected,
        recall=metrics.recall,
        n_episodes=metrics.n_episodes,
        n_false_episodes=metrics.n_false_episodes,
        precision=metrics.precision,
        f1=metrics.f1,
        far_per_1000=metrics.far_per_1000,
        median_delay_steps=metrics.median_delay,
        far_rc=metrics.far_rc,
        arl0_steps=arl0_steps,
        arl1_steps=arl1_steps,
    )


@dataclass(frozen=True)
class _Scored:
    detector: Detector
    alarms: list[Alarm]
    table: AlarmTable


class ExperimentRunner:
    def __init__(self, generator: ScenarioGenerator, truth: GroundTruthProvider) -> None:
        self._generator = generator
        self._truth = truth

    def _score(
        self,
        spec: ScenarioSpec,
        factories: Sequence[DetectorFactory],
        settings: ExperimentSettings,
    ) -> tuple[ObservationRun, list[TruthEvent], list[int], list[_Scored]]:
        """Generate the scenario, feed every detector, and collect ground truth for scoring."""
        run = self._generator.generate(spec)
        truth = self._truth.ground_truth(spec)
        channel_entity = {c.id: c.entity_id for c in run.channels}
        events = truth_events(truth, channel_entity)
        regime_steps = [change.step for change in truth.regime_changes]
        scored = []
        for factory in factories:
            detector = factory(run.channels)
            alarms = feed(detector, run, settings.chunk_rows)
            scored.append(
                _Scored(detector, alarms, AlarmTable(alarm_records(alarms, channel_entity)))
            )
        return run, events, regime_steps, scored

    def run(
        self,
        spec: ScenarioSpec,
        factories: Sequence[DetectorFactory],
        settings: ExperimentSettings,
    ) -> RunResult:
        """Operating point chosen per run with ground truth (oracle matched false-alarm rate)."""
        run, events, regime_steps, scored = self._score(spec, factories, settings)
        results = []
        for item in scored:
            points: dict[Mode, OperatingPoint] = {}
            for mode in ("strict", "lenient"):
                m = at_matched_far(
                    item.table,
                    events,
                    run.observations.n_rows,
                    settings.tolerance_steps,
                    settings.merge_gap_steps,
                    mode,
                    settings.target_far_per_1000,
                    regime_steps,
                )
                points[mode] = _operating_point(
                    mode,
                    m,
                    arl0_steps=(
                        arl0(item.table, run.observations.n_rows, m.threshold)
                        if not events
                        else None
                    ),
                    arl1_steps=arl1(
                        item.table, events, settings.tolerance_steps, mode, m.threshold
                    ),
                )
            results.append(self._result(item, points["strict"], points["lenient"]))
        return self._run_result(spec, run, events, regime_steps, results, "oracle_matched_far")

    def calibrate(
        self,
        specs: Sequence[ScenarioSpec],
        factories: Sequence[DetectorFactory],
        settings: ExperimentSettings,
    ) -> dict[str, float]:
        """One threshold per detector, fixed on **clean** runs (protocol amendment A5b)."""
        tables: dict[str, list[AlarmTable]] = {}
        steps: list[int] = []
        for spec in specs:
            run, events, regime_steps, scored = self._score(spec, factories, settings)
            if events or regime_steps:
                raise ValueError(f"calibration scenario {spec.name!r} must be clean")
            steps.append(run.observations.n_rows)
            for item in scored:
                tables.setdefault(item.detector.detector_id, []).append(item.table)
        return {
            detector_id: calibrate_threshold(
                detector_tables,
                steps,
                settings.merge_gap_steps,
                settings.target_far_per_1000,
            )
            for detector_id, detector_tables in tables.items()
        }

    def run_calibrated(
        self,
        spec: ScenarioSpec,
        factories: Sequence[DetectorFactory],
        thresholds: Mapping[str, float],
        settings: ExperimentSettings,
    ) -> RunResult:
        """Operating point fixed in advance by ``calibrate``; applied unchanged to this run."""
        run, events, regime_steps, scored = self._score(spec, factories, settings)
        results = []
        for item in scored:
            threshold = thresholds[item.detector.detector_id]
            points: dict[Mode, OperatingPoint] = {}
            for mode in ("strict", "lenient"):
                m = compute_metrics(
                    item.table,
                    events,
                    run.observations.n_rows,
                    settings.tolerance_steps,
                    settings.merge_gap_steps,
                    mode,
                    threshold,
                    regime_steps,
                )
                points[mode] = _operating_point(
                    mode,
                    m,
                    arl0_steps=(
                        arl0(item.table, run.observations.n_rows, threshold) if not events else None
                    ),
                    arl1_steps=arl1(item.table, events, settings.tolerance_steps, mode, threshold),
                )
            results.append(self._result(item, points["strict"], points["lenient"]))
        return self._run_result(spec, run, events, regime_steps, results, "calibrated")

    def context_leakage_auroc(self, specs: Sequence[ScenarioSpec]) -> float:
        """Evaluate ADR-0013 context-to-fault leakage without exposing GroundTruth to callers."""
        from tsi.modules.evaluation.application.leakage import context_predictiveness_auroc

        pairs = [(self._generator.generate(spec), self._truth.ground_truth(spec)) for spec in specs]
        return context_predictiveness_auroc(pairs)

    def metadata_leakage_auroc(self, spec: ScenarioSpec) -> float:
        """Evaluate E0 metadata-to-fault AUROC without exposing GroundTruth to callers."""
        from tsi.modules.evaluation.application.leakage import metadata_predictiveness_auroc

        return metadata_predictiveness_auroc(
            self._generator.generate(spec), self._truth.ground_truth(spec)
        )

    @staticmethod
    def _result(item: _Scored, strict: OperatingPoint, lenient: OperatingPoint) -> DetectorResult:
        return DetectorResult(
            detector_id=item.detector.detector_id,
            config_hash=config_hash(item.detector),
            n_alarms=len(item.alarms),
            strict=strict,
            lenient=lenient,
        )

    @staticmethod
    def _run_result(
        spec: ScenarioSpec,
        run: ObservationRun,
        events: Sequence[TruthEvent],
        regime_steps: Sequence[int],
        results: Sequence[DetectorResult],
        operating_point: str,
    ) -> RunResult:
        return RunResult(
            scenario_name=spec.name,
            scenario_hash=run.scenario_hash,
            seed=spec.seed,
            n_steps=run.observations.n_rows,
            n_true_events=len(events),
            n_regime_changes=len(regime_steps),
            results=tuple(results),
            operating_point=operating_point,
        )
