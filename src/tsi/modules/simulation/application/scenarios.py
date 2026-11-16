"""Scenario factories S0 and S1 of the evaluation protocol.

See docs/experiments/evaluation_protocol.md.

Every random choice (which pair changes, where an anomaly sits) is drawn from the scenario seed,
so one number identifies a scenario completely.
"""

from __future__ import annotations

import numpy as np

from tsi.modules.simulation.contracts.scenario import (
    LevelShiftSpec,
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
