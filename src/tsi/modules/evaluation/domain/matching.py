"""Event-level, delay-aware metrics (docs/experiments/evaluation_protocol.md, section 4).

Pure code: no knowledge of simulators or detectors, only of true events and scored alarms.
No point adjustment: an alarm never earns credit for time steps other than its own.

* A **true event** is an interval ``[start, end)`` in which a relation or a channel is abnormal.
* An event is **detected** if a matching alarm with score >= threshold occurs in
  ``[start, start + tolerance]``; its **delay** is the first such step minus ``start``.
* Alarms on the same target closer together than ``merge_gap`` form one **episode**.
* An episode is **false** unless its first alarm lies in ``[start, end + tolerance]`` of a
  matching event. ``far_per_1000`` counts false episodes per 1000 steps of the run.
* ``far_rc`` (false alarms per regime change): the number of false episodes whose first alarm lies
  in ``[t, t + tolerance]`` after a legitimate regime change at step ``t``, averaged over the
  regime changes of the run.
* Matching ``mode``: ``strict`` needs the same relation (or the same channel's entity); ``lenient``
  accepts any alarm that involves one of the event's entities. Lenient mode exists for check E0b,
  where even a detector that cannot name relations gets the benefit of the doubt.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt

Mode = Literal["strict", "lenient"]
EventKind = Literal["relation", "value"]
AlarmKind = Literal["channel", "relation"]


@dataclass(frozen=True)
class TruthEvent:
    kind: EventKind
    entities: frozenset[str]
    start: int
    end: int  # exclusive


@dataclass(frozen=True)
class AlarmRecord:
    kind: AlarmKind
    entities: frozenset[str]
    step: int
    score: float


@dataclass(frozen=True)
class Metrics:
    threshold: float
    n_events: int
    n_detected: int
    recall: float | None
    n_episodes: int
    n_false_episodes: int
    precision: float | None
    f1: float | None
    far_per_1000: float
    median_delay: float | None
    #: False episodes per legitimate regime change within the tolerance window after it; ``None``
    #: when the run has no regime change.
    far_rc: float | None = None


class AlarmTable:
    """Alarms as arrays, sorted by (target, step), for fast evaluation at many thresholds."""

    def __init__(self, alarms: Sequence[AlarmRecord]) -> None:
        targets: dict[tuple[AlarmKind, frozenset[str]], int] = {}
        for alarm in alarms:
            targets.setdefault((alarm.kind, alarm.entities), len(targets))
        self.targets: list[tuple[AlarmKind, frozenset[str]]] = list(targets)
        target_index = np.array([targets[(a.kind, a.entities)] for a in alarms], dtype=np.int64)
        steps = np.array([a.step for a in alarms], dtype=np.int64)
        scores = np.array([a.score for a in alarms], dtype=np.float64)
        order = np.lexsort((steps, target_index))
        self.target_index: npt.NDArray[np.int64] = target_index[order]
        self.steps: npt.NDArray[np.int64] = steps[order]
        self.scores: npt.NDArray[np.float64] = scores[order]

    def __len__(self) -> int:
        return int(self.steps.shape[0])

    def match_matrix(self, events: Sequence[TruthEvent], mode: Mode) -> npt.NDArray[np.bool_]:
        """``matrix[target, event]``: may an alarm on this target count for this event?"""
        matrix = np.zeros((len(self.targets), len(events)), dtype=bool)
        for t, (kind, entities) in enumerate(self.targets):
            for e, event in enumerate(events):
                if mode == "lenient":
                    matrix[t, e] = bool(entities & event.entities)
                else:
                    same_type = (kind == "relation") == (event.kind == "relation")
                    matrix[t, e] = same_type and entities == event.entities
        return matrix


def compute_metrics(
    table: AlarmTable,
    events: Sequence[TruthEvent],
    n_steps: int,
    tolerance: int,
    merge_gap: int,
    mode: Mode,
    threshold: float,
    regime_steps: Sequence[int] = (),
) -> Metrics:
    match = table.match_matrix(events, mode)
    kept = table.scores >= threshold

    delays: list[int] = []
    for e, event in enumerate(events):
        in_window = (
            (
                kept
                & match[table.target_index, e]
                & (table.steps >= event.start)
                & (table.steps <= event.start + tolerance)
            )
            if len(table)
            else np.zeros(0, dtype=bool)
        )
        if in_window.any():
            delays.append(int(table.steps[in_window].min()) - event.start)

    n_episodes = n_false = 0
    false_firsts: list[int] = []
    for t in range(len(table.targets)):
        steps = table.steps[kept & (table.target_index == t)]
        if steps.size == 0:
            continue
        firsts = steps[np.r_[0, np.flatnonzero(np.diff(steps) > merge_gap) + 1]]
        n_episodes += int(firsts.size)
        is_true = np.zeros(firsts.shape, dtype=bool)
        for e, event in enumerate(events):
            if match[t, e]:
                is_true |= (firsts >= event.start) & (firsts <= event.end + tolerance)
        n_false += int((~is_true).sum())
        false_firsts.extend(int(f) for f in firsts[~is_true])

    n_events, n_detected = len(events), len(delays)
    recall = n_detected / n_events if n_events else None
    precision = (n_episodes - n_false) / n_episodes if n_episodes else None
    if recall is None:
        f1 = None
    elif precision is None or precision + recall == 0.0:
        f1 = 0.0
    else:
        f1 = 2.0 * precision * recall / (precision + recall)
    return Metrics(
        threshold=threshold,
        n_events=n_events,
        n_detected=n_detected,
        recall=recall,
        n_episodes=n_episodes,
        n_false_episodes=n_false,
        precision=precision,
        f1=f1,
        far_per_1000=n_false / n_steps * 1000.0,
        median_delay=float(np.median(delays)) if delays else None,
        far_rc=(
            float(
                np.mean([sum(r <= f <= r + tolerance for f in false_firsts) for r in regime_steps])
            )
            if regime_steps
            else None
        ),
    )


def at_matched_far(
    table: AlarmTable,
    events: Sequence[TruthEvent],
    n_steps: int,
    tolerance: int,
    merge_gap: int,
    mode: Mode,
    target_far: float,
    n_candidates: int = 40,
    regime_steps: Sequence[int] = (),
) -> Metrics:
    """Metrics at the lowest candidate threshold whose false-alarm rate is at most ``target_far``.

    Candidates are quantiles of the alarm scores plus infinity (no alarms). The threshold is picked
    with knowledge of the run's ground truth; this is an evaluation device for comparing detectors
    at an equal false-alarm rate, not a statement about how a deployed detector would be tuned.
    """
    candidates: list[float] = []
    if len(table):
        quantiles = np.quantile(table.scores, np.linspace(0.0, 1.0, n_candidates))
        candidates = sorted({float(q) for q in quantiles})
    candidates.append(float("inf"))
    metrics = compute_metrics(
        table, events, n_steps, tolerance, merge_gap, mode, candidates[0], regime_steps
    )
    for threshold in candidates:
        metrics = compute_metrics(
            table, events, n_steps, tolerance, merge_gap, mode, threshold, regime_steps
        )
        if metrics.far_per_1000 <= target_far:
            break
    return metrics


def calibrate_threshold(
    tables: Sequence[AlarmTable],
    n_steps: Sequence[int],
    merge_gap: int,
    target_far: float,
    n_candidates: int = 40,
) -> float:
    """The lowest threshold whose false-alarm rate, pooled over **clean** runs, is at most
    ``target_far`` per 1000 steps. Every alarm on a clean run is false by definition.

    Returns 0.0 when the detector raised no alarm at all on the clean runs (every score qualifies)
    and ``inf`` when even the highest score would exceed the target.
    """
    scores = np.concatenate([table.scores for table in tables]) if tables else np.empty(0)
    if scores.size == 0:
        return 0.0
    candidates = sorted(
        {float(q) for q in np.quantile(scores, np.linspace(0.0, 1.0, n_candidates))}
    )
    candidates.append(float("inf"))
    total_steps = sum(n_steps)
    for threshold in candidates:
        false = sum(
            compute_metrics(table, [], steps, 1, merge_gap, "strict", threshold).n_false_episodes
            for table, steps in zip(tables, n_steps, strict=True)
        )
        if false / total_steps * 1000.0 <= target_far:
            return threshold
    return float("inf")
