"""Built-in domain profiles: generic, smart city, automotive, and IT infrastructure (U-02..U-05).

Each profile builds domain-flavoured ScenarioSpecs purely through ``simulation.contracts``,
keeping the core 100% domain-free (enforced by architecture tests).
"""

from __future__ import annotations

import numpy as np

from tsi.modules.profiles.contracts import DomainProfile
from tsi.modules.simulation.contracts import (
    ContextSpec,
    ContextSwitchSpec,
    ModeSpec,
    RelationChangeSpec,
    RelationSpec,
    ScenarioSpec,
)


def _paired(n_entities: int, rho: float) -> tuple[RelationSpec, ...]:
    return tuple(RelationSpec(a=2 * k, b=2 * k + 1, rho=rho) for k in range(n_entities // 2))


def _switches(seed: int, n_steps: int, n_switches: int = 3) -> tuple[int, ...]:
    rng = np.random.default_rng(np.random.SeedSequence([seed, 2]))
    segment = (n_steps - 1200) // n_switches
    return tuple(800 + k * segment + int(rng.integers(0, segment // 3)) for k in range(n_switches))


def _make_profile(
    *,
    name: str,
    entity_kind: str,
    context_label: str,
    step_seconds: int,
    n_entities: int,
    autocorrelation: float,
    seasonal_amplitude: float,
    seasonal_period_steps: int,
    base_rho: float,
    mode1_rho: float,
    mean_shift: float,
    fault_delta: float = -0.5,
    plausibility_bounds: tuple[float, float] | None = None,
) -> DomainProfile:
    n_steps = 4000
    modes = (
        ModeSpec(relations=_paired(n_entities, base_rho)),
        ModeSpec(relations=_paired(n_entities, mode1_rho), mean_shift=mean_shift),
    )

    def build_c0(seed: int) -> ScenarioSpec:
        return ScenarioSpec(
            name=f"{name}-C0",
            seed=seed,
            n_entities=n_entities,
            n_steps=n_steps,
            step_seconds=step_seconds,
            autocorrelation=autocorrelation,
            seasonal_amplitude=seasonal_amplitude,
            seasonal_period_steps=seasonal_period_steps,
            context=ContextSpec(modes=modes, initial_mode=0, switches=()),
        )

    def build_c1(seed: int) -> ScenarioSpec:
        return ScenarioSpec(
            name=f"{name}-C1",
            seed=seed,
            n_entities=n_entities,
            n_steps=n_steps,
            step_seconds=step_seconds,
            autocorrelation=autocorrelation,
            seasonal_amplitude=seasonal_amplitude,
            seasonal_period_steps=seasonal_period_steps,
            context=ContextSpec(modes=modes, initial_mode=1, switches=()),
        )

    def build_s2(seed: int) -> ScenarioSpec:
        sw = tuple(
            ContextSwitchSpec(step=step, mode=(k + 1) % 2)
            for k, step in enumerate(_switches(seed, n_steps))
        )
        return ScenarioSpec(
            name=f"{name}-S2",
            seed=seed,
            n_entities=n_entities,
            n_steps=n_steps,
            step_seconds=step_seconds,
            autocorrelation=autocorrelation,
            seasonal_amplitude=seasonal_amplitude,
            seasonal_period_steps=seasonal_period_steps,
            context=ContextSpec(modes=modes, initial_mode=0, switches=sw),
        )

    def build_s3a(seed: int) -> ScenarioSpec:
        sw_steps = _switches(seed, n_steps)
        sw = tuple(
            ContextSwitchSpec(step=step, mode=(k + 1) % 2) for k, step in enumerate(sw_steps)
        )
        starts = [500, *[s + 200 for s in sw_steps]]
        ends = [*[s - 50 for s in sw_steps], n_steps - 200]
        stretches = [
            (a, b, idx % 2)
            for idx, (a, b) in enumerate(zip(starts, ends, strict=True))
            if b - a >= 300
        ]
        rng = np.random.default_rng(np.random.SeedSequence([seed, 3]))
        m0 = [s for s in stretches if s[2] == 0]
        m1 = [s for s in stretches if s[2] == 1]
        chosen = [m0[int(rng.integers(0, len(m0)))], m1[int(rng.integers(0, len(m1)))]]
        chosen.sort(key=lambda item: item[0])
        pairs = [int(p) for p in rng.choice(n_entities // 2, size=2, replace=False)]
        changes = tuple(
            RelationChangeSpec(
                a=2 * pair,
                b=2 * pair + 1,
                start_step=(st := int(rng.integers(a, b - 300 + 1))),
                end_step=st + 300,
                rho=(base_rho if mode == 0 else mode1_rho) + fault_delta,
            )
            for pair, (a, b, mode) in zip(pairs, chosen, strict=True)
        )
        return ScenarioSpec(
            name=f"{name}-S3a",
            seed=seed,
            n_entities=n_entities,
            n_steps=n_steps,
            step_seconds=step_seconds,
            autocorrelation=autocorrelation,
            seasonal_amplitude=seasonal_amplitude,
            seasonal_period_steps=seasonal_period_steps,
            context=ContextSpec(modes=modes, initial_mode=0, switches=sw),
            relation_changes=changes,
        )

    return DomainProfile(
        name=name,
        entity_kind=entity_kind,
        context_label=context_label,
        step_seconds=step_seconds,
        n_entities=n_entities,
        autocorrelation=autocorrelation,
        seasonal_amplitude=seasonal_amplitude,
        seasonal_period_steps=seasonal_period_steps,
        base_rho=base_rho,
        mode1_rho=mode1_rho,
        mean_shift=mean_shift,
        fault_delta=fault_delta,
        plausibility_bounds=plausibility_bounds,
        build_s2=build_s2,
        build_s3a=build_s3a,
        build_c0=build_c0,
        build_c1=build_c1,
    )


GENERIC_PROFILE = _make_profile(
    name="generic",
    entity_kind="generic",
    context_label="operating_mode",
    step_seconds=60,
    n_entities=8,
    autocorrelation=0.70,
    seasonal_amplitude=0.50,
    seasonal_period_steps=1440,
    base_rho=0.80,
    mode1_rho=0.20,
    mean_shift=1.0,
)

SMART_CITY_PROFILE = _make_profile(
    name="smart-city",
    entity_kind="road_sensor",
    context_label="weather_traffic_regime",
    step_seconds=300,
    n_entities=10,
    autocorrelation=0.75,
    seasonal_amplitude=0.80,
    seasonal_period_steps=288,  # 24h at 5-minute cadence
    base_rho=0.82,
    mode1_rho=0.25,
    mean_shift=0.8,
    plausibility_bounds=(-50.0, 50.0),
)

AUTOMOTIVE_PROFILE = _make_profile(
    name="automotive",
    entity_kind="ecu_sensor",
    context_label="driving_mode",
    step_seconds=1,
    n_entities=8,
    autocorrelation=0.82,
    seasonal_amplitude=0.15,
    seasonal_period_steps=600,
    base_rho=0.85,
    mode1_rho=0.25,
    mean_shift=1.2,
    plausibility_bounds=(-50.0, 50.0),
)

IT_INFRA_PROFILE = _make_profile(
    name="it-infra",
    entity_kind="microservice",
    context_label="release_load_regime",
    step_seconds=60,
    n_entities=12,
    autocorrelation=0.55,
    seasonal_amplitude=0.60,
    seasonal_period_steps=1440,
    base_rho=0.78,
    mode1_rho=0.18,
    mean_shift=0.9,
    plausibility_bounds=(-50.0, 50.0),
)

ALL_PROFILES: tuple[DomainProfile, ...] = (
    GENERIC_PROFILE,
    SMART_CITY_PROFILE,
    AUTOMOTIVE_PROFILE,
    IT_INFRA_PROFILE,
)
