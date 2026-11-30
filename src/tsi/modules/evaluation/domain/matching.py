"""Event-level, delay-aware metrics (docs/experiments/evaluation_protocol.md, section 4 & A6).

Pure code: no knowledge of simulators or detectors, only of true events and scored alarms.
No point adjustment: an alarm never earns credit for time steps other than its own.

* A **true event** is an interval ``[start, end)`` in which a relation or a channel is abnormal.
* An event is **detected** if a matching alarm with score >= threshold occurs in
  ``[start, start + tolerance]``; its **delay** is the first such step minus ``start``.
* Alarms on the same target closer together than ``merge_gap`` form one **episode**.
* An episode is **false** unless its first alarm lies in ``[start, end + tolerance]`` of a
  matching event. ``far_per_1000`` counts false episodes per 1000 steps of the run.
* Event-level **precision** is ``n_detected / (n_detected + n_false_episodes)`` (undefined when the
  denominator is zero), so late alarms outside ``[start, start + tolerance]`` and fragmented
  episodes on a single long fault cannot inflate Localisation F1 (protocol amendment A6b).
* ``far_rc`` (false alarms per regime change): the number of false episodes whose first alarm lies
  in ``[t, t + tolerance]`` after a legitimate regime change at step ``t``, averaged over the
  regime changes of the run.
* Threshold selection (``at_matched_far`` and ``calibrate_threshold``) uses an exact descending
  score-level interval sweep (protocol amendment A6a), selecting the lowest unique alarm score
  ``tau`` such that ``far(t) <= target_far`` for every ``t >= tau`` (monotone-safe against episode
  splitting and invariant to lowering ``report_threshold``).
* Matching ``mode``: ``strict`` needs the same relation (or the same channel's entity); ``lenient``
  accepts any alarm that involves one of the event's entities. Lenient mode exists for check E0b,
  where even a detector that cannot name relations gets the benefit of the doubt.
"""

from __future__ import annotations

from bisect import bisect_left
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
    denom = n_detected + n_false
    precision = n_detected / denom if denom > 0 else None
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


def _insert_alarm(
    lefts: list[int],
    episodes: list[tuple[int, int, bool]],
    step: int,
    step_is_true: bool,
    merge_gap: int,
) -> int:
    """Activate one alarm at ``step`` inside a target's sorted episode list.

    Returns the change in false-episode count for this target. Each episode is
    ``(left_step, right_step, first_is_true)`` and consecutive episodes are separated by more
    than ``merge_gap`` steps.
    """
    idx = bisect_left(lefts, step)
    if idx < len(episodes) and episodes[idx][0] == step:
        return 0
    if idx > 0 and step <= episodes[idx - 1][1]:
        return 0

    merge_left = idx > 0 and step - episodes[idx - 1][1] <= merge_gap
    merge_right = idx < len(episodes) and episodes[idx][0] - step <= merge_gap

    if merge_left and merge_right:
        l1, _, t1 = episodes[idx - 1]
        _, r2, t2 = episodes[idx]
        episodes[idx - 1 : idx + 1] = [(l1, r2, t1)]
        del lefts[idx]
        return -int(not t2)
    if merge_left:
        l1, _, t1 = episodes[idx - 1]
        episodes[idx - 1] = (l1, step, t1)
        return 0
    if merge_right:
        _, r2, t2 = episodes[idx]
        episodes[idx] = (step, r2, step_is_true)
        lefts[idx] = step
        return int(not step_is_true) - int(not t2)
    episodes.insert(idx, (step, step, step_is_true))
    lefts.insert(idx, step)
    return int(not step_is_true)


def _exact_threshold(
    tables: Sequence[AlarmTable],
    events_per_table: Sequence[Sequence[TruthEvent]],
    total_steps: int,
    tolerance: int,
    merge_gap: int,
    mode: Mode,
    target_far: float,
    *,
    empty_threshold: float,
) -> float:
    """Lowest unique alarm score ``tau`` such that pooled ``far(t) <= target_far`` for all
    ``t >= tau`` (protocol amendment A6a).

    Alarms across all tables are activated in descending score order (ties processed atomically).
    Stopping at the first score where pooled FAR exceeds ``target_far`` guarantees both exactness
    and monotonicity safety when raising a threshold would split an episode.
    """
    all_scores: list[npt.NDArray[np.float64]] = []
    all_steps: list[npt.NDArray[np.int64]] = []
    all_keys: list[npt.NDArray[np.int64]] = []
    all_true: list[npt.NDArray[np.bool_]] = []

    key_offset = 0
    for table, events in zip(tables, events_per_table, strict=True):
        if len(table) == 0:
            continue
        is_true = np.zeros(len(table), dtype=bool)
        if events:
            match = table.match_matrix(events, mode)
            for e, event in enumerate(events):
                is_true |= (
                    match[table.target_index, e]
                    & (table.steps >= event.start)
                    & (table.steps <= event.end + tolerance)
                )
        all_scores.append(table.scores)
        all_steps.append(table.steps)
        all_keys.append(table.target_index + key_offset)
        all_true.append(is_true)
        key_offset += len(table.targets)

    if not all_scores:
        return empty_threshold

    scores = np.concatenate(all_scores)
    steps = np.concatenate(all_steps)
    keys = np.concatenate(all_keys)
    truths = np.concatenate(all_true)

    order = np.argsort(-scores, kind="mergesort")
    s_sorted = scores[order]
    t_sorted = steps[order]
    k_sorted = keys[order]
    tr_sorted = truths[order]

    lefts_by_key: list[list[int]] = [[] for _ in range(key_offset)]
    episodes_by_key: list[list[tuple[int, int, bool]]] = [[] for _ in range(key_offset)]

    false_count = 0
    best = float("inf")
    n = int(s_sorted.shape[0])
    i = 0
    while i < n:
        score = float(s_sorted[i])
        while i < n and float(s_sorted[i]) == score:
            key = int(k_sorted[i])
            false_count += _insert_alarm(
                lefts_by_key[key],
                episodes_by_key[key],
                int(t_sorted[i]),
                bool(tr_sorted[i]),
                merge_gap,
            )
            i += 1
        if false_count / total_steps * 1000.0 <= target_far:
            best = score
        else:
            break
    return best


def at_matched_far(
    table: AlarmTable,
    events: Sequence[TruthEvent],
    n_steps: int,
    tolerance: int,
    merge_gap: int,
    mode: Mode,
    target_far: float,
    regime_steps: Sequence[int] = (),
) -> Metrics:
    """Metrics at the lowest exact alarm score ``tau`` whose false-alarm rate stays at most
    ``target_far`` for every threshold ``t >= tau``.

    The threshold is picked with knowledge of the run's ground truth; this is an evaluation device
    for comparing detectors at an equal false-alarm rate, not a description of deployment.
    """
    threshold = _exact_threshold(
        [table],
        [events],
        n_steps,
        tolerance,
        merge_gap,
        mode,
        target_far,
        empty_threshold=float("inf"),
    )
    return compute_metrics(
        table, events, n_steps, tolerance, merge_gap, mode, threshold, regime_steps
    )


def calibrate_threshold(
    tables: Sequence[AlarmTable],
    n_steps: Sequence[int],
    merge_gap: int,
    target_far: float,
) -> float:
    """The lowest exact score threshold whose false-alarm rate, pooled over **clean** runs, stays
    at most ``target_far`` per 1000 steps for every higher threshold. Every alarm on a clean run is
    false by definition.

    Returns 0.0 when the detector raised no alarm at all on the clean runs (every score qualifies)
    and ``inf`` when even the highest score would exceed the target.
    """
    total_steps = sum(n_steps)
    if total_steps <= 0:
        return 0.0
    return _exact_threshold(
        tables,
        [() for _ in tables],
        total_steps,
        1,
        merge_gap,
        "strict",
        target_far,
        empty_threshold=0.0,
    )


def calibration_error(
    empirical_far: float,
    target_far: float,
) -> float:
    """Relative deviation ``|empirical_far - target_far| / target_far`` (protocol section 4)."""
    if target_far <= 0.0:
        raise ValueError("target_far must be positive")
    return abs(empirical_far - target_far) / target_far


def arl0(
    table: AlarmTable,
    n_steps: int,
    threshold: float,
    warmup_steps: int = 0,
) -> float:
    """Average Run Length under normal operation (ARL0): mean steps between false alarms after
    ``warmup_steps``, or ``n_steps - warmup_steps`` when no alarm fires (censored)."""
    horizon = max(n_steps - warmup_steps, 1)
    steps = table.steps[(table.scores >= threshold) & (table.steps >= warmup_steps)]
    if steps.size == 0:
        return float(horizon)
    ordered = np.unique(steps)
    gaps = np.diff(np.r_[warmup_steps, ordered])
    return float(np.mean(gaps))


def arl1(
    table: AlarmTable,
    events: Sequence[TruthEvent],
    tolerance: int,
    mode: Mode,
    threshold: float,
) -> float | None:
    """Average Run Length to detection (ARL1): mean detection delay over detected events (steps)."""
    if not events or len(table) == 0:
        return None
    match = table.match_matrix(events, mode)
    kept = table.scores >= threshold
    delays: list[int] = []
    for e, event in enumerate(events):
        in_window = (
            kept
            & match[table.target_index, e]
            & (table.steps >= event.start)
            & (table.steps <= event.start + tolerance)
        )
        if in_window.any():
            delays.append(int(table.steps[in_window].min()) - event.start)
    return float(np.mean(delays)) if delays else None
