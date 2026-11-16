"""Simulator tests. They cover the checks of experiment E0 that need no detector:
determinism, seed independence, agreement of ground truth with the data, label-free output,
and the defining property of scenario S1 (relations change, marginals do not)."""

from __future__ import annotations

import hashlib
from dataclasses import fields
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from pydantic import ValidationError

from tsi.modules.simulation import contracts
from tsi.modules.simulation.application.scenarios import s0_value_anomalies, s1_relation_change
from tsi.modules.simulation.application.simulator import Simulator, scenario_hash
from tsi.modules.simulation.contracts import (
    LevelShiftSpec,
    ObservationRun,
    RelationChangeSpec,
    RelationSpec,
    ScenarioSpec,
    SpikeSpec,
)
from tsi.modules.simulation.contracts.ground_truth import GroundTruth
from tsi.modules.simulation.domain import generator
from tsi.shared.domain.model import ObservationStatus, RelationOrigin

SIM = Simulator()

# Golden hashes (E0). They pin the simulator output for fixed seeds against the library versions
# in uv.lock (NumPy random streams are not guaranteed stable across NumPy versions). If a lock
# update changes them, inspect why, then update the constants and record it in the commit message.
GOLDEN_SCENARIO_HASH = {
    "S0": "59f3ae74c605cac6bc19cd42e66de4fd55137efb53a14a1d0b8046d45108a221",
    "S1": "f4596940ec5a67d79ebb48f5bf34f4112d4e85d39b4f8a295af80bd2a0982016",
}
GOLDEN_VALUES_HASH = {
    "S0": "57f9853a6a6e7360e4f59cbd10cfb82065b1e98caceffd07288f6d8efb0acf19",
    "S1": "f1a7b4fba0b810ee4eb4dc5ac9565abbce912f14ffac071adb23e5d9abfce7dd",
}


def values_hash(spec: ScenarioSpec) -> str:
    values = SIM.generate(spec).observations.values
    return hashlib.sha256(np.round(values, 6).tobytes()).hexdigest()


def params(**overrides: object) -> generator.GeneratorParams:
    base: dict[str, object] = {
        "seed": 7,
        "n_entities": 4,
        "n_steps": 600,
        "autocorrelation": 0.7,
        "seasonal_amplitude": 0.0,
        "seasonal_period_steps": 100,
        "base_correlations": ((0, 1, 0.8),),
    }
    base.update(overrides)
    return generator.GeneratorParams(**base)  # type: ignore[arg-type]


class TestDeterminismAndSeeds:
    def test_the_same_parameters_give_identical_values(self) -> None:
        first = generator.simulate(params()).values
        second = generator.simulate(params()).values

        assert np.array_equal(first, second)

    def test_a_different_seed_gives_different_values(self) -> None:
        assert not np.array_equal(
            generator.simulate(params(seed=1)).values, generator.simulate(params(seed=2)).values
        )

    def test_adding_an_entity_leaves_the_earlier_series_unchanged(self) -> None:
        small = generator.simulate(params(n_entities=3)).values
        large = generator.simulate(params(n_entities=5)).values

        assert np.array_equal(small, large[:, :3])

    def test_golden_hashes_pin_the_output_for_fixed_seeds(self) -> None:
        specs = {"S0": s0_value_anomalies(1), "S1": s1_relation_change(1)}

        assert {k: scenario_hash(v) for k, v in specs.items()} == GOLDEN_SCENARIO_HASH
        assert {k: values_hash(v) for k, v in specs.items()} == GOLDEN_VALUES_HASH

    def test_the_scenario_hash_depends_on_the_specification(self) -> None:
        spec = s1_relation_change(1)

        assert scenario_hash(spec) == scenario_hash(s1_relation_change(1))
        assert scenario_hash(spec) != scenario_hash(s1_relation_change(2))
        assert scenario_hash(spec) != scenario_hash(
            spec.model_copy(update={"autocorrelation": 0.5})
        )


class TestObservationRun:
    def test_it_contains_no_ground_truth(self) -> None:
        names = {f.name for f in fields(ObservationRun)}

        assert names == {
            "scenario_hash",
            "entities",
            "channels",
            "declared_relations",
            "observations",
        }

    def test_the_public_contracts_do_not_export_ground_truth(self) -> None:
        assert "GroundTruth" not in contracts.__all__
        assert "ground_truth" not in contracts.__all__
        assert not hasattr(contracts, "GroundTruth")

    def test_the_batch_is_regular_utc_and_fully_present(self) -> None:
        spec = s1_relation_change(1, n_steps=300)
        batch = SIM.generate(spec).observations

        assert batch.times[0] == np.datetime64("2026-01-01T00:00:00", "ns")
        assert set(np.diff(batch.times).tolist()) == {60 * 10**9}
        assert np.all(batch.status == ObservationStatus.OK)
        assert (batch.n_rows, batch.n_channels) == (300, 8)

    def test_entities_and_channels_use_generic_names_only(self) -> None:
        run = SIM.generate(s1_relation_change(1))

        assert {e.kind for e in run.entities} == {"generic"}
        assert [c.id for c in run.channels] == [f"e{i}.value" for i in range(8)]

    def test_topology_is_declared_only_on_request(self) -> None:
        hidden = SIM.generate(s1_relation_change(1))
        shown = SIM.generate(s1_relation_change(1, declare_topology=True))

        assert hidden.declared_relations == ()
        assert len(shown.declared_relations) == 4
        assert all(
            r.origin is RelationOrigin.DECLARED and not r.directed for r in shown.declared_relations
        )


class TestGroundTruthMatchesTheData:
    def test_injected_anomalies_are_exactly_where_the_truth_says(self) -> None:
        spec = s0_value_anomalies(3)
        clean = spec.model_copy(update={"spikes": (), "level_shifts": ()})
        difference = (
            SIM.generate(spec).observations.values - SIM.generate(clean).observations.values
        )
        truth = SIM.ground_truth(spec)

        expected = np.zeros(difference.shape, dtype=bool)
        for anomaly in truth.value_anomalies:
            column = int(anomaly.channel_id[1:].split(".")[0])
            expected[anomaly.start_step : anomaly.end_step, column] = True
        assert np.array_equal(np.abs(difference) > 1e-12, expected)
        assert len(truth.value_anomalies) == 14

    def test_relation_faults_mirror_the_specification(self) -> None:
        spec = s1_relation_change(5)
        truth = SIM.ground_truth(spec)

        assert truth.scenario_hash == scenario_hash(spec)
        assert [(f.entity_a, f.entity_b, f.start_step) for f in truth.relation_faults] == [
            (f"e{c.a}", f"e{c.b}", c.start_step) for c in spec.relation_changes
        ]
        assert all((f.rho_before, f.rho_after) == (0.8, 0.0) for f in truth.relation_faults)
        assert all(f.end_step == spec.n_steps for f in truth.relation_faults)
        first = truth.relation_faults[0]
        assert first.start_time == datetime(2026, 1, 1, tzinfo=UTC) + timedelta(
            seconds=60 * first.start_step
        )

    def test_the_initial_relations_are_reported(self) -> None:
        truth = SIM.ground_truth(s1_relation_change(1))

        assert [(r.entity_a, r.entity_b, r.rho) for r in truth.initial_relations] == [
            ("e0", "e1", 0.8),
            ("e2", "e3", 0.8),
            ("e4", "e5", 0.8),
            ("e6", "e7", 0.8),
        ]

    def test_ground_truth_is_a_pure_function_of_the_specification(self) -> None:
        spec = s1_relation_change(4)

        assert SIM.ground_truth(spec) == SIM.ground_truth(spec)
        assert isinstance(SIM.ground_truth(spec), GroundTruth)


class TestScenarioS1RelationChangeWithUnchangedMarginals:
    @pytest.mark.parametrize("seed", [1, 2, 3])
    def test_correlation_changes_while_marginals_do_not(self, seed: int) -> None:
        spec = s1_relation_change(seed).model_copy(update={"seasonal_amplitude": 0.0})
        values = SIM.generate(spec).observations.values

        for fault in SIM.ground_truth(spec).relation_faults:
            a, b, start = int(fault.entity_a[1:]), int(fault.entity_b[1:]), fault.start_step
            before, after = slice(600, start - 50), slice(start + 100, None)
            corr_before = np.corrcoef(values[before, a], values[before, b])[0, 1]
            corr_after = np.corrcoef(values[after, a], values[after, b])[0, 1]
            assert abs(corr_before - 0.8) < 0.1
            assert abs(corr_after) < 0.15
            for column in (a, b):
                ratio = np.std(values[after, column]) / np.std(values[before, column])
                shift = abs(values[after, column].mean() - values[before, column].mean())
                assert 0.8 < ratio < 1.25
                assert shift / np.std(values[:, column]) < 0.4

    def test_a_marginal_detector_cannot_single_out_the_changed_channels(self) -> None:
        """Precursor of check E0b (the real one needs the M0 detector): no channel's own
        statistics change at the fault, so the largest per-channel excursion is ordinary."""
        spec = s1_relation_change(1).model_copy(update={"seasonal_amplitude": 0.0})
        values = SIM.generate(spec).observations.values
        centred = (values - np.median(values, axis=0)) / values.std(axis=0)

        assert np.abs(centred).max() < 5.0


class TestFactoriesAndSpecifications:
    def test_factories_are_deterministic_in_the_seed(self) -> None:
        assert s0_value_anomalies(9) == s0_value_anomalies(9)
        assert s1_relation_change(9) == s1_relation_change(9)
        assert s1_relation_change(9) != s1_relation_change(10)

    def test_s0_places_anomalies_after_the_warm_up(self) -> None:
        spec = s0_value_anomalies(2)

        assert all(s.step >= 500 for s in spec.spikes)
        assert all(s.start_step >= 500 for s in spec.level_shifts)
        assert all(5.0 <= abs(s.magnitude) <= 8.0 for s in spec.spikes)

    def test_s1_changes_distinct_pairs_in_the_middle_of_the_run(self) -> None:
        spec = s1_relation_change(2, n_changes=3)

        assert len({(c.a, c.b) for c in spec.relation_changes}) == 3
        assert all(1500 <= c.start_step < 2500 for c in spec.relation_changes)

    def test_s1_rejects_an_impossible_number_of_changes(self) -> None:
        with pytest.raises(ValueError, match="n_changes"):
            s1_relation_change(1, n_changes=5)

    def test_specifications_are_immutable_and_reject_unknown_fields(self) -> None:
        spec = s1_relation_change(1)

        with pytest.raises(ValidationError):
            spec.seed = 5  # type: ignore[misc]
        with pytest.raises(ValidationError):
            ScenarioSpec(name="x", seed=1, n_entities=4, n_steps=100, surprise=True)  # type: ignore[call-arg]

    @pytest.mark.parametrize(
        "update",
        [
            {"relations": (RelationSpec(a=0, b=9, rho=0.5),)},
            {"relations": (RelationSpec(a=0, b=1, rho=0.5), RelationSpec(a=1, b=0, rho=0.2))},
            {"relation_changes": (RelationChangeSpec(a=0, b=1, start_step=500, rho=0.1),)},
            {"spikes": (SpikeSpec(entity=0, step=500, magnitude=5.0),)},
            {
                "level_shifts": (
                    LevelShiftSpec(entity=0, start_step=10, end_step=500, magnitude=3.0),
                )
            },
            {"start": datetime(2026, 1, 1)},
        ],
    )
    def test_invalid_specifications_are_rejected(self, update: dict[str, object]) -> None:
        with pytest.raises(ValidationError):
            ScenarioSpec(name="x", seed=1, n_entities=4, n_steps=100, **update)

    def test_degenerate_pieces_are_rejected(self) -> None:
        with pytest.raises(ValidationError):
            RelationSpec(a=1, b=1, rho=0.5)
        with pytest.raises(ValidationError):
            RelationChangeSpec(a=0, b=1, start_step=10, end_step=10, rho=0.1)
        with pytest.raises(ValidationError):
            SpikeSpec(entity=0, step=1, magnitude=0.0)

    def test_a_set_of_correlations_that_is_not_a_valid_matrix_is_rejected_at_run_time(self) -> None:
        impossible = params(
            n_entities=3, base_correlations=((0, 1, -0.9), (0, 2, -0.9), (1, 2, -0.9))
        )

        with pytest.raises(ValueError, match="valid correlation matrix"):
            generator.simulate(impossible)
