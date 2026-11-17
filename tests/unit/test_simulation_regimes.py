"""Context channel, operating modes, gradual transitions and scenarios S2, S3a, S3b (ADR-0013)."""

from __future__ import annotations

import hashlib
from collections.abc import Callable

import numpy as np
import pytest
from pydantic import ValidationError

from tsi.modules.simulation.application.scenarios import (
    regime_switch_steps,
    s0_value_anomalies,
    s1_relation_change,
    s2_regime_changes,
    s3a_faults_in_stable_regimes,
    s3b_fault_at_regime_change,
)
from tsi.modules.simulation.application.simulator import Simulator, scenario_hash
from tsi.modules.simulation.contracts import (
    ContextSpec,
    ContextSwitchSpec,
    ModeSpec,
    RelationChangeSpec,
    RelationSpec,
    ScenarioSpec,
)
from tsi.modules.simulation.domain import generator
from tsi.shared.domain.model import ChannelRole, ValueType

SIM = Simulator()

# Golden hashes for seed 1 (see the note in test_simulation.py about NumPy versions).
# S3a and S3b changed once, when faults became relative to the mode (protocol amendment A5).
GOLDEN = {
    "S2": (
        "7cb57278b71e06e964916631a0087e1d0fbb2155b9a1678267e8c3dca58c21e4",
        "dfe66ea61dd37561ffa2d63a8f463782704c274223bf872bc445087c6374615d",
    ),
    "S2-ramp": (
        "38095d082947df79d538f1a3e79d085a6df488852457775f69b1f497927f0aef",
        "46197cdf4a81fbdd35a9e73e9267988ad19f3b45e8e08c62303d54106f20e958",
    ),
    "S3a": (
        "4a1a15219a2ca7e49e8587fd9b3a71e45874af79236f2be37e5546fa9a0bdf63",
        "b8be201d3bbbb7d1a0aeede90b433ada83b9a29490fcfdf05f71d056965501d4",
    ),
    "S3b": (
        "2730f8aa30b1f32c96fdb8f6f8ae38f7cc6b76b38ca85e59c39ac2cbf93307e7",
        "9f5e489113b6248dbd780f25b4f8cacee3b662335b6d09d7abe094a4c1616f9a",
    ),
}


def flat(seed: int = 1, **kw: object) -> ScenarioSpec:
    return s2_regime_changes(seed, **kw).model_copy(update={"seasonal_amplitude": 0.0})  # type: ignore[arg-type]


class TestContextChannel:
    def test_the_context_is_an_extra_categorical_channel_with_the_context_role(self) -> None:
        run = SIM.generate(s2_regime_changes(1))
        last = run.channels[-1]

        assert run.observations.n_channels == 9
        assert run.observations.channel_ids[-1] == "ctx.mode"
        assert (last.role, last.value_type) == (ChannelRole.CONTEXT, ValueType.CATEGORICAL)
        assert all(c.role is ChannelRole.SIGNAL for c in run.channels[:-1])
        assert "ctx" in {e.id for e in run.entities}

    def test_the_context_reports_the_mode_from_the_switch_step_on(self) -> None:
        spec = s2_regime_changes(1)
        values = SIM.generate(spec).observations.column("ctx.mode")
        steps = regime_switch_steps(1, 4000, 3)

        assert values[steps[0] - 1] == 0.0
        assert values[steps[0]] == 1.0
        assert values[steps[1] - 1] == 1.0
        assert values[steps[1]] == 0.0
        assert set(np.unique(values)) == {0.0, 1.0}

    def test_scenarios_without_context_have_no_context_channel_and_no_regimes(self) -> None:
        run = SIM.generate(s1_relation_change(1))

        assert run.observations.n_channels == 8
        assert all(c.role is ChannelRole.SIGNAL for c in run.channels)
        assert SIM.ground_truth(s1_relation_change(1)).regime_changes == ()
        assert SIM.ground_truth(s0_value_anomalies(1)).regime_changes == ()

    def test_declared_topology_follows_the_initial_mode(self) -> None:
        spec = s2_regime_changes(1).model_copy(update={"declare_topology": True})

        assert len(SIM.generate(spec).declared_relations) == 4


class TestModesBehaveAsSpecified:
    @pytest.mark.parametrize("seed", [1, 2, 3])
    def test_correlation_and_mean_follow_the_mode(self, seed: int) -> None:
        spec = flat(seed)
        values = SIM.generate(spec).observations.values
        switches = [r.step for r in SIM.ground_truth(spec).regime_changes]
        stable = [
            (600, switches[0] - 50),
            (switches[0] + 100, switches[1] - 50),
            (switches[1] + 100, switches[2] - 50),
            (switches[2] + 100, 4000),
        ]
        for index, (start, stop) in enumerate(stable):
            window = values[start:stop]
            corr = np.corrcoef(window[:, 0], window[:, 1])[0, 1]
            expected = 0.8 if index % 2 == 0 else 0.2
            assert abs(corr - expected) < 0.2

        mode0 = np.concatenate([values[a:b, :8] for a, b in (stable[0], stable[2])])
        mode1 = np.concatenate([values[a:b, :8] for a, b in (stable[1], stable[3])])
        shift = (mode1.mean(axis=0) - mode0.mean(axis=0)) / values[:, :8].std(axis=0)
        assert np.all(shift > 0.5)
        assert np.all(shift < 1.6)

    def test_a_transition_blends_linearly_between_the_modes(self) -> None:
        params = generator.GeneratorParams(
            seed=1,
            n_entities=2,
            n_steps=400,
            autocorrelation=0.5,
            seasonal_amplitude=0.0,
            seasonal_period_steps=100,
            base_correlations=(),
            modes=(
                generator.Mode(relations=((0, 1, 0.8),), mean_shift=0.0),
                generator.Mode(relations=((0, 1, 0.0),), mean_shift=2.0),
            ),
            switches=(generator.Switch(step=100, mode=1, transition=10),),
        )

        before = generator._correlation_matrix(params, 99)[0, 1]
        halfway = generator._correlation_matrix(params, 104)[0, 1]  # share (104 - 100 + 1) / 10
        done = generator._correlation_matrix(params, 109)[0, 1]
        later = generator._correlation_matrix(params, 300)[0, 1]

        assert before == pytest.approx(0.8)
        assert halfway == pytest.approx(0.8 * 0.5)
        assert done == pytest.approx(0.0)
        assert later == pytest.approx(0.0)
        assert generator._mode_weights(params, 99) == {0: 1.0}
        assert generator._mode_weights(params, 104) == {
            0: pytest.approx(0.5),
            1: pytest.approx(0.5),
        }
        assert generator._mode_weights(params, 150) == {1: 1.0}

    def test_the_context_jumps_while_the_process_follows_gradually(self) -> None:
        spec = flat(1, transition_steps=50)
        run = SIM.generate(spec)
        truth = SIM.ground_truth(spec)

        assert [r.transition_steps for r in truth.regime_changes] == [50, 50, 50]
        step = truth.regime_changes[0].step
        assert run.observations.column("ctx.mode")[step] == 1.0  # at once

    def test_adding_entities_leaves_the_earlier_signals_unchanged(self) -> None:
        small = SIM.generate(s2_regime_changes(1, n_entities=4)).observations
        large = SIM.generate(s2_regime_changes(1, n_entities=6)).observations

        assert np.array_equal(small.values[:, :4], large.values[:, :4])

    def test_marginals_do_not_depend_on_the_correlation_structure(self) -> None:
        """Only the mean shift differs between modes; spread is the same (unit-diagonal design)."""
        spec = s2_regime_changes(1, mean_shift=0.0).model_copy(update={"seasonal_amplitude": 0.0})
        values = SIM.generate(spec).observations.values
        switches = [r.step for r in SIM.ground_truth(spec).regime_changes]
        mode0 = values[600 : switches[0] - 50, :8]
        mode1 = values[switches[0] + 100 : switches[1] - 50, :8]

        assert np.all(np.abs(mode1.std(axis=0) / mode0.std(axis=0) - 1.0) < 0.3)


class TestScenarioDefinitions:
    def test_s2_has_regime_changes_and_no_faults(self) -> None:
        truth = SIM.ground_truth(s2_regime_changes(2))

        assert len(truth.regime_changes) == 3
        assert truth.relation_faults == ()
        assert truth.value_anomalies == ()

    @pytest.mark.parametrize("seed", [1, 2, 3, 4])
    @pytest.mark.parametrize("transition", [0, 50])
    def test_s3a_faults_lie_in_stable_stretches_away_from_every_switch(
        self, seed: int, transition: int
    ) -> None:
        spec = s3a_faults_in_stable_regimes(seed, transition_steps=transition)
        truth = SIM.ground_truth(spec)
        switches = [r.step for r in truth.regime_changes]

        assert len(truth.relation_faults) == 2
        assert len({(f.entity_a, f.entity_b) for f in truth.relation_faults}) == 2
        for fault in truth.relation_faults:
            assert fault.start_step >= 500
            for switch in switches:
                # The interval is [start, end): at least 300 steps remain before a switch and
                # 300 steps after its transition before the fault starts.
                assert not (
                    switch - 300 < fault.end_step and fault.start_step < switch + transition + 300
                )

    @pytest.mark.parametrize("seed", [1, 2, 3, 4])
    def test_s3b_faults_start_shortly_after_a_switch(self, seed: int) -> None:
        truth = SIM.ground_truth(s3b_fault_at_regime_change(seed))
        switches = [r.step for r in truth.regime_changes]

        assert len(truth.relation_faults) == 2
        for fault in truth.relation_faults:
            delays = [fault.start_step - s for s in switches if fault.start_step >= s]
            assert 50 <= min(delays) <= 150

    @pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
    @pytest.mark.parametrize("factory", [s3a_faults_in_stable_regimes, s3b_fault_at_regime_change])
    def test_faults_are_a_fixed_step_away_from_the_correlation_of_the_mode_in_force(
        self, seed: int, factory: Callable[..., ScenarioSpec]
    ) -> None:
        for fault in SIM.ground_truth(factory(seed)).relation_faults:
            assert fault.rho_after - fault.rho_before == pytest.approx(-0.5)
            assert fault.rho_before in (pytest.approx(0.8), pytest.approx(0.2))
        regime_gap = 0.8 - 0.2
        assert (
            regime_gap > 0.5
        )  # a static reference cannot separate fault from regime by size alone

    def test_faults_and_regime_changes_are_kept_apart_in_the_ground_truth(self) -> None:
        truth = SIM.ground_truth(s3b_fault_at_regime_change(1))

        assert len(truth.regime_changes) == 3
        assert len(truth.relation_faults) == 2

    def test_s3_factories_reject_impossible_requests(self) -> None:
        with pytest.raises(ValueError, match="requested faults"):
            s3a_faults_in_stable_regimes(1, n_faults=9)
        with pytest.raises(ValueError, match="requested faults"):
            s3b_fault_at_regime_change(1, n_faults=9)

    def test_golden_hashes_pin_the_regime_scenarios(self) -> None:
        specs = {
            "S2": s2_regime_changes(1),
            "S2-ramp": s2_regime_changes(1, transition_steps=50),
            "S3a": s3a_faults_in_stable_regimes(1),
            "S3b": s3b_fault_at_regime_change(1),
        }
        for name, spec in specs.items():
            values = SIM.generate(spec).observations.values
            digest = hashlib.sha256(np.round(values, 6).tobytes()).hexdigest()
            assert (scenario_hash(spec), digest) == GOLDEN[name], name

    def test_a_context_changes_the_scenario_hash_and_the_absence_of_one_does_not(self) -> None:
        with_context = s2_regime_changes(1)

        assert scenario_hash(with_context) != scenario_hash(
            with_context.model_copy(update={"context": None})
        )
        # Scenarios without context keep the hash they had before the field existed: the golden
        # hashes of S0 and S1 in test_simulation.py pin that.


class TestContextValidation:
    MODES = (
        ModeSpec(relations=(RelationSpec(a=0, b=1, rho=0.8),)),
        ModeSpec(relations=(RelationSpec(a=0, b=1, rho=0.2),), mean_shift=1.0),
    )

    def spec(self, **overrides: object) -> ScenarioSpec:
        context = overrides.pop("context", ContextSpec(modes=self.MODES))
        return ScenarioSpec(
            name="x",
            seed=1,
            n_entities=4,
            n_steps=1000,
            context=context,
            **overrides,
        )

    def test_a_valid_context_is_accepted(self) -> None:
        context = ContextSpec(
            modes=self.MODES,
            switches=(
                ContextSwitchSpec(step=100, mode=1, transition_steps=20),
                ContextSwitchSpec(step=300, mode=0),
            ),
        )

        assert self.spec(context=context).context is not None

    @pytest.mark.parametrize(
        ("context", "message"),
        [
            (ContextSpec(modes=MODES, initial_mode=5), "initial_mode"),
            (
                ContextSpec(modes=MODES, switches=(ContextSwitchSpec(step=10, mode=7),)),
                "does not exist",
            ),
            (
                ContextSpec(modes=MODES, switches=(ContextSwitchSpec(step=10, mode=0),)),
                "change the mode",
            ),
            (ContextSpec(modes=MODES, switches=(ContextSwitchSpec(step=2000, mode=1),)), "outside"),
            (
                ContextSpec(
                    modes=MODES,
                    switches=(
                        ContextSwitchSpec(step=100, mode=1, transition_steps=50),
                        ContextSwitchSpec(step=120, mode=0),
                    ),
                ),
                "overlap",
            ),
            (
                ContextSpec(
                    modes=(ModeSpec(relations=(RelationSpec(a=0, b=9, rho=0.5),)), ModeSpec())
                ),
                "out of range",
            ),
            (
                ContextSpec(
                    modes=(
                        ModeSpec(
                            relations=(
                                RelationSpec(a=0, b=1, rho=0.5),
                                RelationSpec(a=1, b=0, rho=0.2),
                            )
                        ),
                        ModeSpec(),
                    )
                ),
                "once per mode",
            ),
        ],
    )
    def test_invalid_contexts_are_rejected(self, context: ContextSpec, message: str) -> None:
        with pytest.raises(ValidationError, match=message):
            self.spec(context=context)

    def test_a_context_needs_at_least_two_modes(self) -> None:
        with pytest.raises(ValidationError):
            ContextSpec(modes=(ModeSpec(),))

    def test_relations_outside_the_modes_are_not_allowed_with_a_context(self) -> None:
        with pytest.raises(ValidationError, match="relations must be empty"):
            self.spec(relations=(RelationSpec(a=0, b=1, rho=0.5),))

    def test_faults_can_be_combined_with_a_context(self) -> None:
        spec = self.spec(
            relation_changes=(RelationChangeSpec(a=0, b=1, start_step=500, end_step=600, rho=-0.5),)
        )

        assert len(spec.relation_changes) == 1
