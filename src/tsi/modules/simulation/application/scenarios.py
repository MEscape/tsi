"""Scenario factories S0 and S1 of the evaluation protocol.

See docs/experiments/evaluation_protocol.md.

Every random choice (which pair changes, where an anomaly sits) is drawn from the scenario seed,
so one number identifies a scenario completely.
"""

from __future__ import annotations

import numpy as np

from tsi.modules.simulation.contracts.scenario import (
    ContextSpec,
    ContextSwitchSpec,
    LevelShiftSpec,
    ModeSpec,
    RelationChangeSpec,
    RelationSpec,
    ScenarioSpec,
    SpikeSpec,
)

_WARM_UP_STEPS = 500


def _paired_relations(n_entities: int, rho: float) -> tuple[RelationSpec, ...]:
    """Entities are coupled in pairs (0,1), (2,3), ... with correlation ``rho``."""
    return tuple(RelationSpec(a=2 * k, b=2 * k + 1, rho=rho) for k in range(n_entities // 2))


def _rng(seed: int, purpose: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([seed, purpose]))


def s0_value_anomalies(
    seed: int, n_entities: int = 8, n_steps: int = 4000, n_spikes: int = 10, n_shifts: int = 4
) -> ScenarioSpec:
    """S0: spikes and level shifts on single channels. Sanity check for baselines."""
    rng = _rng(seed, 0)
    spikes = tuple(
        SpikeSpec(
            entity=int(rng.integers(0, n_entities)),
            step=int(rng.integers(_WARM_UP_STEPS, n_steps)),
            magnitude=float(rng.choice([-1.0, 1.0]) * rng.uniform(5.0, 8.0)),
        )
        for _ in range(n_spikes)
    )
    shifts = []
    for _ in range(n_shifts):
        start = int(rng.integers(_WARM_UP_STEPS, n_steps - 200))
        shifts.append(
            LevelShiftSpec(
                entity=int(rng.integers(0, n_entities)),
                start_step=start,
                end_step=start + int(rng.integers(50, 151)),
                magnitude=float(rng.choice([-1.0, 1.0]) * rng.uniform(3.0, 4.0)),
            )
        )
    return ScenarioSpec(
        name="S0-value-anomalies",
        seed=seed,
        n_entities=n_entities,
        n_steps=n_steps,
        relations=_paired_relations(n_entities, 0.6),
        spikes=spikes,
        level_shifts=tuple(shifts),
    )


def s1_relation_change(
    seed: int,
    n_entities: int = 8,
    n_steps: int = 4000,
    n_changes: int = 2,
    base_rho: float = 0.8,
    new_rho: float = 0.0,
    declare_topology: bool = False,
) -> ScenarioSpec:
    """S1: the coupling of some pairs changes while every channel's marginal stays the same."""
    n_pairs = n_entities // 2
    if not 1 <= n_changes <= n_pairs:
        raise ValueError(f"n_changes must be between 1 and {n_pairs}")
    rng = _rng(seed, 1)
    pairs = rng.choice(n_pairs, size=n_changes, replace=False)
    changes = tuple(
        RelationChangeSpec(
            a=2 * int(k),
            b=2 * int(k) + 1,
            start_step=int(rng.integers(n_steps * 3 // 8, n_steps * 5 // 8)),
            rho=new_rho,
        )
        for k in sorted(int(p) for p in pairs)
    )
    return ScenarioSpec(
        name="S1-relation-change",
        seed=seed,
        n_entities=n_entities,
        n_steps=n_steps,
        relations=_paired_relations(n_entities, base_rho),
        relation_changes=changes,
        declare_topology=declare_topology,
    )


def _regime_spec(
    name: str,
    seed: int,
    n_entities: int,
    n_steps: int,
    n_switches: int,
    transition_steps: int,
    base_rho: float,
    mode1_rho: float,
    mean_shift: float,
    fault_pairs_and_starts: tuple[tuple[int, int], ...] = (),
    fault_duration: int = 300,
    fault_delta: float = -0.5,
) -> ScenarioSpec:
    """Two operating modes that alternate (mode 0, 1, 0, ...); faults, if any, act on top.

    A fault changes the pair's correlation by ``fault_delta`` **relative to the correlation of
    the mode in force**: its size does not depend on the regime and, with the defaults, is smaller
    than the difference between the two regimes (0.5 against 0.6).
    """
    modes = (
        ModeSpec(relations=_paired_relations(n_entities, base_rho)),
        ModeSpec(relations=_paired_relations(n_entities, mode1_rho), mean_shift=mean_shift),
    )
    switches = tuple(
        ContextSwitchSpec(step=step, mode=(k + 1) % 2, transition_steps=transition_steps)
        for k, step in enumerate(regime_switch_steps(seed, n_steps, n_switches))
    )
    switch_steps = [sw.step for sw in switches]

    def faulty_rho(start: int) -> float:
        mode = (
            sum(step <= start for step in switch_steps) % 2
        )  # mode 0, 1, 0, ... after each switch
        rho = (base_rho, mode1_rho)[mode] + fault_delta
        if not -1.0 < rho < 1.0:
            raise ValueError("the fault would push a correlation outside (-1, 1)")
        return rho

    changes = tuple(
        RelationChangeSpec(
            a=2 * pair,
            b=2 * pair + 1,
            start_step=start,
            end_step=start + fault_duration,
            rho=faulty_rho(start),
        )
        for pair, start in fault_pairs_and_starts
    )
    return ScenarioSpec(
        name=name,
        seed=seed,
        n_entities=n_entities,
        n_steps=n_steps,
        context=ContextSpec(modes=modes, switches=switches),
        relation_changes=changes,
    )


def regime_switch_steps(seed: int, n_steps: int, n_switches: int) -> tuple[int, ...]:
    """Steps of the regime switches: one per equal segment after a 800-step start, with jitter."""
    rng = _rng(seed, 2)
    segment = (n_steps - 1200) // n_switches
    return tuple(800 + k * segment + int(rng.integers(0, segment // 3)) for k in range(n_switches))


def s2_regime_changes(
    seed: int,
    n_entities: int = 8,
    n_steps: int = 4000,
    n_switches: int = 3,
    transition_steps: int = 0,
    base_rho: float = 0.8,
    mode1_rho: float = 0.2,
    mean_shift: float = 1.0,
) -> ScenarioSpec:
    """S2: legitimate regime changes only, no fault. In mode 1 the pair correlations drop and every
    channel's mean shifts. ``transition_steps`` > 0 makes the system follow gradually."""
    return _regime_spec(
        "S2-regime-changes",
        seed,
        n_entities,
        n_steps,
        n_switches,
        transition_steps,
        base_rho,
        mode1_rho,
        mean_shift,
    )


def _stable_stretches(
    switch_steps: tuple[int, ...], transition_steps: int, n_steps: int
) -> list[tuple[int, int]]:
    """Intervals between regimes, from 500 rows in (the training prefix of static detectors) and
    excluding a tolerance of 300 steps after each switch and before the next."""
    starts = [500, *[s + transition_steps + 300 for s in switch_steps]]
    ends = [*[s - 300 for s in switch_steps], n_steps - 300]
    return [(a, b) for a, b in zip(starts, ends, strict=True)]


def s3a_faults_in_stable_regimes(
    seed: int,
    n_entities: int = 8,
    n_steps: int = 4000,
    n_switches: int = 3,
    transition_steps: int = 0,
    n_faults: int = 2,
    fault_duration: int = 300,
    base_rho: float = 0.8,
    mode1_rho: float = 0.2,
    mean_shift: float = 1.0,
) -> ScenarioSpec:
    """S3a: S2 plus true relation faults placed inside stable stretches, away from any switch."""
    rng = _rng(seed, 3)
    stretches = [
        (a, b)
        for a, b in _stable_stretches(
            regime_switch_steps(seed, n_steps, n_switches), transition_steps, n_steps
        )
        if b - a >= fault_duration
    ]
    n_pairs = n_entities // 2
    if not 1 <= n_faults <= min(len(stretches), n_pairs):
        raise ValueError("not enough stable stretches or pairs for the requested faults")
    chosen = sorted(int(i) for i in rng.choice(len(stretches), size=n_faults, replace=False))
    pairs = [int(p) for p in rng.choice(n_pairs, size=n_faults, replace=False)]
    placed = tuple(
        (pair, int(rng.integers(stretches[i][0], stretches[i][1] - fault_duration + 1)))
        for pair, i in zip(pairs, chosen, strict=True)
    )
    return _regime_spec(
        "S3a-faults-in-stable-regimes",
        seed,
        n_entities,
        n_steps,
        n_switches,
        transition_steps,
        base_rho,
        mode1_rho,
        mean_shift,
        placed,
        fault_duration,
    )


def s3b_fault_at_regime_change(
    seed: int,
    n_entities: int = 8,
    n_steps: int = 4000,
    n_switches: int = 3,
    transition_steps: int = 0,
    n_faults: int = 2,
    fault_duration: int = 300,
    base_rho: float = 0.8,
    mode1_rho: float = 0.2,
    mean_shift: float = 1.0,
) -> ScenarioSpec:
    """S3b (adversarial): S2 plus true faults that start 50 to 150 steps after a regime switch, so a
    detector cannot tell the fault from the regime change by timing alone."""
    rng = _rng(seed, 4)
    switches = regime_switch_steps(seed, n_steps, n_switches)
    n_pairs = n_entities // 2
    if not 1 <= n_faults <= min(len(switches), n_pairs):
        raise ValueError("not enough switches or pairs for the requested faults")
    chosen = sorted(int(i) for i in rng.choice(len(switches), size=n_faults, replace=False))
    pairs = [int(p) for p in rng.choice(n_pairs, size=n_faults, replace=False)]
    placed = tuple(
        (pair, switches[i] + int(rng.integers(50, 151)))
        for pair, i in zip(pairs, chosen, strict=True)
    )
    return _regime_spec(
        "S3b-fault-at-regime-change",
        seed,
        n_entities,
        n_steps,
        n_switches,
        transition_steps,
        base_rho,
        mode1_rho,
        mean_shift,
        placed,
        fault_duration,
    )


def c0_clean(seed: int, n_entities: int = 8, n_steps: int = 4000) -> ScenarioSpec:
    """Calibration scenario C0: a clean stationary system with the mode-0 structure. No faults, no
    regime changes (protocol amendment A5b)."""
    return ScenarioSpec(
        name="C0-clean-mode0",
        seed=seed,
        n_entities=n_entities,
        n_steps=n_steps,
        relations=_paired_relations(n_entities, 0.8),
    )


def c1_clean(seed: int, n_entities: int = 8, n_steps: int = 4000) -> ScenarioSpec:
    """Calibration scenario C1: a clean stationary system with the mode-1 structure."""
    return ScenarioSpec(
        name="C1-clean-mode1",
        seed=seed,
        n_entities=n_entities,
        n_steps=n_steps,
        relations=_paired_relations(n_entities, 0.2),
    )
