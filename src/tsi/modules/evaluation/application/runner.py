"""Runs detectors on a simulated scenario and scores them against the (private) ground truth.

This is the only place where ground truth and detector output meet. Detectors receive observation
batches only and are fed strictly in time order.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable, Sequence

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
    at_matched_far,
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


def _operating_point(mode: Mode, metrics: Metrics) -> OperatingPoint:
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
    )


class ExperimentRunner:
    def __init__(self, generator: ScenarioGenerator, truth: GroundTruthProvider) -> None:
        self._generator = generator
        self._truth = truth

    def run(
        self,
        spec: ScenarioSpec,
        factories: Sequence[DetectorFactory],
        settings: ExperimentSettings,
    ) -> RunResult:
        run = self._generator.generate(spec)
        truth = self._truth.ground_truth(spec)
        events = truth_events(truth, {c.id: c.entity_id for c in run.channels})
        regime_steps = [change.step for change in truth.regime_changes]
        channel_entity = {c.id: c.entity_id for c in run.channels}
        results = []
        for factory in factories:
            detector = factory(run.channels)
            alarms = feed(detector, run, settings.chunk_rows)
            table = AlarmTable(alarm_records(alarms, channel_entity))
            points = {
                mode: _operating_point(
                    mode,
                    at_matched_far(
                        table,
                        events,
                        run.observations.n_rows,
                        settings.tolerance_steps,
                        settings.merge_gap_steps,
                        mode,
                        settings.target_far_per_1000,
                        settings.threshold_candidates,
                        regime_steps,
                    ),
                )
                for mode in ("strict", "lenient")
            }
            results.append(
                DetectorResult(
                    detector_id=detector.detector_id,
                    config_hash=config_hash(detector),
                    n_alarms=len(alarms),
                    strict=points["strict"],
                    lenient=points["lenient"],
                )
            )
        return RunResult(
            scenario_name=spec.name,
            scenario_hash=run.scenario_hash,
            seed=spec.seed,
            n_steps=run.observations.n_rows,
            n_true_events=len(events),
            n_regime_changes=len(regime_steps),
            results=tuple(results),
        )
