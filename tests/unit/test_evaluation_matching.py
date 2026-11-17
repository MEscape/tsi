"""Hand-computed cases for the event-level metrics."""

from __future__ import annotations

import pytest

from tsi.modules.evaluation.domain.matching import (
    AlarmRecord,
    AlarmTable,
    TruthEvent,
    at_matched_far,
    calibrate_threshold,
    compute_metrics,
)

PAIR = frozenset({"e1", "e2"})
OTHER = frozenset({"e3", "e4"})
EVENT = TruthEvent("relation", PAIR, start=100, end=300)
TOL, GAP, N = 50, 10, 1000


def relation(entities: frozenset[str], step: int, score: float = 1.0) -> AlarmRecord:
    return AlarmRecord("relation", entities, step, score)


def channel(entity: str, step: int, score: float = 1.0) -> AlarmRecord:
    return AlarmRecord("channel", frozenset({entity}), step, score)


def metrics(alarms: list[AlarmRecord], events: list[TruthEvent] | None = None, **kw: object):  # type: ignore[no-untyped-def]
    args = {"mode": "strict", "threshold": 0.0, **kw}
    return compute_metrics(
        AlarmTable(alarms),
        events if events is not None else [EVENT],
        N,
        TOL,
        GAP,
        **args,  # type: ignore[arg-type]
    )


class TestDetectionAndDelay:
    def test_the_first_matching_alarm_in_the_window_gives_the_delay(self) -> None:
        result = metrics([relation(PAIR, 120), relation(PAIR, 121), relation(PAIR, 122)])

        assert (result.n_events, result.n_detected, result.recall) == (1, 1, 1.0)
        assert result.median_delay == 20.0
        assert result.n_episodes == 1
        assert result.n_false_episodes == 0
        assert result.precision == 1.0

    def test_the_window_includes_start_and_start_plus_tolerance(self) -> None:
        assert metrics([relation(PAIR, 100)]).median_delay == 0.0
        assert metrics([relation(PAIR, 150)]).n_detected == 1
        assert metrics([relation(PAIR, 151)]).n_detected == 0

    def test_a_late_alarm_inside_the_event_is_not_a_detection_but_not_a_false_alarm(self) -> None:
        result = metrics([relation(PAIR, 200)])

        assert result.n_detected == 0
        assert result.n_false_episodes == 0

    def test_an_alarm_before_the_event_is_false(self) -> None:
        result = metrics([relation(PAIR, 99)])

        assert result.n_detected == 0
        assert result.n_false_episodes == 1

    def test_the_tolerance_extends_the_end_of_the_false_alarm_zone(self) -> None:
        assert metrics([relation(PAIR, 350)]).n_false_episodes == 0
        assert metrics([relation(PAIR, 351)]).n_false_episodes == 1


class TestEpisodesAndFalseAlarms:
    def test_alarms_closer_than_the_gap_form_one_episode(self) -> None:
        alarms = [relation(OTHER, 500), relation(OTHER, 510), relation(OTHER, 521)]

        result = metrics(alarms)

        assert result.n_episodes == 2  # 510-500 = 10 merges, 521-510 = 11 splits
        assert result.n_false_episodes == 2
        assert result.far_per_1000 == 2.0

    def test_the_false_alarm_rate_is_per_thousand_steps_of_the_run(self) -> None:
        table = AlarmTable([relation(OTHER, 500), relation(OTHER, 900)])

        short = compute_metrics(table, [EVENT], 500 * 4, TOL, GAP, "strict", 0.0)
        long = compute_metrics(table, [EVENT], 5000, TOL, GAP, "strict", 0.0)

        assert short.far_per_1000 == pytest.approx(1.0)  # 2 false episodes in 2000 steps
        assert long.far_per_1000 == pytest.approx(0.4)  # 2 false episodes in 5000 steps

    def test_false_alarms_on_other_targets_do_not_count_as_detection(self) -> None:
        result = metrics([relation(OTHER, 120)])

        assert result.n_detected == 0
        assert result.n_false_episodes == 1

    def test_precision_recall_and_f1(self) -> None:
        alarms = [relation(PAIR, 120), relation(OTHER, 500), relation(OTHER, 700)]

        result = metrics(alarms)

        assert result.precision == pytest.approx(1 / 3)
        assert result.recall == 1.0
        assert result.f1 == pytest.approx(2 * (1 / 3) * 1.0 / (1 / 3 + 1.0))

    def test_without_events_recall_is_undefined(self) -> None:
        result = metrics([relation(OTHER, 5)], events=[])

        assert result.recall is None
        assert result.f1 is None
        assert result.n_false_episodes == 1

    def test_without_alarms_nothing_is_detected_and_precision_is_undefined(self) -> None:
        result = metrics([])

        assert (result.n_detected, result.n_episodes, result.precision) == (0, 0, None)
        assert result.recall == 0.0
        assert result.f1 == 0.0


class TestMatchingModes:
    def test_strict_needs_the_same_relation(self) -> None:
        assert metrics([relation(frozenset({"e1", "e9"}), 120)]).n_detected == 0

    def test_strict_does_not_let_a_channel_alarm_detect_a_relation(self) -> None:
        result = metrics([channel("e1", 120)])

        assert result.n_detected == 0
        assert result.n_false_episodes == 1

    def test_lenient_accepts_any_alarm_involving_an_entity_of_the_event(self) -> None:
        by_channel = metrics([channel("e1", 120)], mode="lenient")
        by_overlap = metrics([relation(frozenset({"e2", "e9"}), 130)], mode="lenient")

        assert (by_channel.n_detected, by_channel.n_false_episodes) == (1, 0)
        assert by_overlap.n_detected == 1

    def test_lenient_still_rejects_alarms_on_unrelated_entities(self) -> None:
        assert metrics([channel("e9", 120)], mode="lenient").n_detected == 0

    def test_value_events_are_matched_by_channel_alarms_in_strict_mode(self) -> None:
        spike = TruthEvent("value", frozenset({"e1"}), 400, 401)

        assert metrics([channel("e1", 400)], events=[spike]).n_detected == 1
        assert metrics([relation(PAIR, 400)], events=[spike]).n_detected == 0


class TestThresholds:
    def test_alarms_below_the_threshold_are_ignored(self) -> None:
        alarms = [relation(PAIR, 120, 0.9), relation(OTHER, 500, 0.4)]

        assert metrics(alarms, threshold=0.5).n_false_episodes == 0
        assert metrics(alarms, threshold=0.0).n_false_episodes == 1

    def test_matched_far_chooses_the_lowest_threshold_that_meets_the_target(self) -> None:
        alarms = [
            relation(PAIR, 120, 1.0),
            relation(OTHER, 500, 0.2),
            relation(OTHER, 700, 0.3),
        ]

        result = at_matched_far(AlarmTable(alarms), [EVENT], N, TOL, GAP, "strict", target_far=0.5)

        assert 0.3 < result.threshold <= 1.0  # above both false alarms, not above the true one
        assert result.far_per_1000 == 0.0
        assert result.recall == 1.0

    def test_matched_far_keeps_every_alarm_when_the_target_is_loose(self) -> None:
        alarms = [relation(PAIR, 120, 1.0), relation(OTHER, 500, 0.2)]

        result = at_matched_far(AlarmTable(alarms), [EVENT], N, TOL, GAP, "strict", target_far=5.0)

        assert result.threshold == pytest.approx(0.2)
        assert result.n_false_episodes == 1

    def test_matched_far_can_fall_back_to_no_alarms(self) -> None:
        alarms = [relation(OTHER, 500, 0.2), relation(OTHER, 700, 0.3)]

        result = at_matched_far(AlarmTable(alarms), [EVENT], N, TOL, GAP, "strict", target_far=0.0)

        assert result.n_episodes == 0
        assert result.recall == 0.0

    def test_matched_far_with_no_alarms_at_all(self) -> None:
        result = at_matched_far(AlarmTable([]), [EVENT], N, TOL, GAP, "strict", target_far=1.0)

        assert (result.n_episodes, result.recall) == (0, 0.0)


class TestFalseAlarmsPerRegimeChange:
    """Regime changes are legitimate, so alarms soon after one are false alarms (protocol 4)."""

    def far_rc(self, alarms: list[AlarmRecord], regimes: list[int]) -> float | None:
        return compute_metrics(AlarmTable(alarms), [], N, TOL, GAP, "strict", 0.0, regimes).far_rc

    def test_counts_false_episodes_in_the_window_after_each_regime_change(self) -> None:
        alarms = [
            relation(OTHER, 420),  # 20 after the first regime change
            relation(frozenset({"e5", "e6"}), 430),  # another target, also inside
            relation(OTHER, 700),  # outside every window
        ]

        assert self.far_rc(alarms, [400, 800]) == 1.0  # (2 + 0) / 2 regime changes

    def test_the_window_is_inclusive_at_both_ends(self) -> None:
        assert self.far_rc([relation(OTHER, 400)], [400]) == 1.0
        assert self.far_rc([relation(OTHER, 450)], [400]) == 1.0  # 400 + TOL
        assert self.far_rc([relation(OTHER, 451)], [400]) == 0.0
        assert self.far_rc([relation(OTHER, 399)], [400]) == 0.0

    def test_it_is_undefined_without_regime_changes(self) -> None:
        assert self.far_rc([relation(OTHER, 420)], []) is None

    def test_alarms_that_detect_a_true_event_are_not_counted(self) -> None:
        metrics = compute_metrics(
            AlarmTable([relation(PAIR, 120)]), [EVENT], N, TOL, GAP, "strict", 0.0, [100]
        )

        assert metrics.far_rc == 0.0

    def test_an_episode_counts_once_at_its_first_alarm(self) -> None:
        alarms = [relation(OTHER, 410), relation(OTHER, 415), relation(OTHER, 420)]

        assert self.far_rc(alarms, [400]) == 1.0

    def test_the_threshold_removes_alarms_from_the_count(self) -> None:
        table = AlarmTable([relation(OTHER, 420, 0.3), relation(frozenset({"e5", "e6"}), 430, 0.9)])

        low = compute_metrics(table, [], N, TOL, GAP, "strict", 0.0, [400]).far_rc
        high = compute_metrics(table, [], N, TOL, GAP, "strict", 0.5, [400]).far_rc

        assert (low, high) == (2.0, 1.0)

    def test_matched_far_passes_the_regime_changes_through(self) -> None:
        result = at_matched_far(
            AlarmTable([relation(OTHER, 420, 0.3)]), [], N, TOL, GAP, "strict", 5.0, 10, [400]
        )

        assert result.far_rc == 1.0


class TestCalibration:
    """Thresholds fixed on clean runs: every alarm there is false, rates are pooled over runs."""

    def tables(self) -> tuple[list[AlarmTable], list[int]]:
        run_a = AlarmTable([relation(OTHER, 100, 0.2), relation(OTHER, 400, 0.4)])
        run_b = AlarmTable([relation(OTHER, 300, 0.6), relation(OTHER, 700, 0.8)])
        return [run_a, run_b], [1000, 1000]

    def test_picks_the_lowest_threshold_meeting_the_pooled_target(self) -> None:
        tables, steps = self.tables()

        # 4 false episodes in 2000 steps is 2 per 1000 at the lowest score; target 1 needs 2.
        threshold = calibrate_threshold(tables, steps, GAP, target_far=1.0, n_candidates=40)
        kept = [a for t in tables for a in t.scores if a >= threshold]

        assert len(kept) == 2
        assert 0.4 < threshold <= 0.6

    def test_a_loose_target_keeps_every_alarm(self) -> None:
        tables, steps = self.tables()

        assert calibrate_threshold(tables, steps, GAP, target_far=5.0) == pytest.approx(0.2)

    def test_a_zero_target_silences_the_detector(self) -> None:
        tables, steps = self.tables()

        assert calibrate_threshold(tables, steps, GAP, target_far=0.0) == float("inf")

    def test_the_rate_is_pooled_over_runs_not_averaged_per_run(self) -> None:
        busy = AlarmTable([relation(OTHER, s, 1.0) for s in (100, 300, 500, 700)])  # 4 episodes
        quiet = AlarmTable([])
        # 4 episodes over 4000 steps = 1.0 per 1000 in total, although the busy run alone has 4.0
        assert calibrate_threshold([busy, quiet], [1000, 3000], GAP, target_far=1.0) == 1.0

    def test_no_alarms_on_clean_runs_means_every_score_qualifies(self) -> None:
        assert calibrate_threshold([AlarmTable([]), AlarmTable([])], [1000, 1000], GAP, 1.0) == 0.0
        assert calibrate_threshold([], [], GAP, 1.0) == 0.0

    def test_alarms_that_merge_into_one_episode_count_once(self) -> None:
        run = AlarmTable([relation(OTHER, 100, 0.5), relation(OTHER, 105, 0.5)])

        assert calibrate_threshold([run], [1000], GAP, target_far=1.0) == pytest.approx(0.5)
