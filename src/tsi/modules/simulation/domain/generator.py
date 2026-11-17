"""Pure generation of coupled, stationary-marginal systems.

Model. For each step ``t`` the latent state is ``x[t] = phi * x[t-1] + sqrt(1 - phi^2) * eps[t]``
with ``eps[t] ~ N(0, R(t))`` and ``R(t)`` a correlation matrix (unit diagonal). Because the diagonal
of ``R`` is one, every channel keeps a standard-normal marginal whatever ``R(t)`` is. A change of a
relation therefore changes the correlation structure only, which is the property scenario S1 needs:
simple per-channel statistics cannot see it. Observed values are
``mean_i + scale_i * (x_i + seasonal_i)`` plus injected value anomalies.

Seeding. One master seed spawns one child stream per entity, which supplies that entity's noise,
seasonal phase, mean and scale. Adding an entity at the end therefore leaves the series of earlier
entities unchanged, provided the relations among them are unchanged (the Cholesky factor of a
leading block does not depend on later rows).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np
import numpy.typing as npt

_MIN_EIGENVALUE = 1e-8


@dataclass(frozen=True)
class CorrelationChange:
    a: int
    b: int
    start: int
    end: int  # exclusive
    rho: float


@dataclass(frozen=True)
class Spike:
    entity: int
    step: int
    magnitude: float


@dataclass(frozen=True)
class LevelShift:
    entity: int
    start: int
    end: int  # exclusive
    magnitude: float


@dataclass(frozen=True)
class Mode:
    """An operating mode: the correlation structure of the signals and a mean shift in standard
    deviations applied to every signal."""

    relations: tuple[tuple[int, int, float], ...]
    mean_shift: float = 0.0


@dataclass(frozen=True)
class Switch:
    """From ``step`` the context reports ``mode``; the process follows over ``transition`` steps
    (0 means at once) by a linear blend of the old and the new mode."""

    step: int
    mode: int
    transition: int = 0


@dataclass(frozen=True)
class GeneratorParams:
    seed: int
    n_entities: int
    n_steps: int
    autocorrelation: float
    seasonal_amplitude: float
    seasonal_period_steps: int
    base_correlations: tuple[tuple[int, int, float], ...]
    changes: tuple[CorrelationChange, ...] = ()
    spikes: tuple[Spike, ...] = ()
    level_shifts: tuple[LevelShift, ...] = ()
    modes: tuple[Mode, ...] = ()
    initial_mode: int = 0
    switches: tuple[Switch, ...] = ()


@dataclass(frozen=True)
class AppliedChange:
    a: int
    b: int
    start: int
    end: int
    rho_before: float
    rho_after: float


@dataclass(frozen=True)
class AppliedSwitch:
    step: int
    from_mode: int
    to_mode: int
    transition: int


@dataclass(frozen=True)
class SimulationOutput:
    values: npt.NDArray[np.float64]  # shape (n_steps, n_entities)
    applied_changes: tuple[AppliedChange, ...]
    #: Mode reported by the context at every step; ``None`` when the scenario has no context.
    context: npt.NDArray[np.float64] | None = None
    applied_switches: tuple[AppliedSwitch, ...] = ()


def _pairs_matrix(n: int, relations: Sequence[tuple[int, int, float]]) -> npt.NDArray[np.float64]:
    matrix = np.eye(n)
    for a, b, rho in relations:
        matrix[a, b] = matrix[b, a] = rho
    return matrix


def _mode_weights(params: GeneratorParams, step: int) -> dict[int, float]:
    """How much of each mode's structure is in force at ``step`` (weights sum to one)."""
    previous, current, since, ramp = params.initial_mode, params.initial_mode, 0, 0
    for switch in params.switches:
        if switch.step > step:
            break
        previous, current, since, ramp = current, switch.mode, switch.step, switch.transition
    if ramp > 0 and previous != current:
        share = min(1.0, (step - since + 1) / ramp)
        return {previous: 1.0 - share, current: share} if share < 1.0 else {current: 1.0}
    return {current: 1.0}


def _correlation_matrix(
    params: GeneratorParams, step: int, with_changes: bool = True
) -> npt.NDArray[np.float64]:
    """The correlation matrix in force at ``step``: the (blended) mode structure, then faults on
    top (later faults override earlier ones)."""
    n = params.n_entities
    if params.modes:
        matrix = np.zeros((n, n))
        for mode, weight in _mode_weights(params, step).items():
            matrix += weight * _pairs_matrix(n, params.modes[mode].relations)
    else:
        matrix = _pairs_matrix(n, params.base_correlations)
    if with_changes:
        for change in params.changes:
            if change.start <= step < change.end:
                matrix[change.a, change.b] = matrix[change.b, change.a] = change.rho
    return matrix


def _cholesky(matrix: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    if float(np.linalg.eigvalsh(matrix).min()) < _MIN_EIGENVALUE:
        raise ValueError("the requested correlations do not form a valid correlation matrix")
    return np.linalg.cholesky(matrix)


def simulate(params: GeneratorParams) -> SimulationOutput:
    n, steps, phi = params.n_entities, params.n_steps, params.autocorrelation
    # One stream per entity supplies its noise column, then its phase, mean and scale, in that
    # fixed order. Nothing about an entity depends on how many entities exist.
    streams = np.random.SeedSequence(params.seed).spawn(n)
    z = np.empty((steps, n))
    phases = np.empty(n)
    means = np.empty(n)
    scales = np.empty(n)
    for i in range(n):
        rng = np.random.default_rng(streams[i])
        z[:, i] = rng.standard_normal(steps)
        phases[i] = rng.uniform(0.0, 2.0 * np.pi)
        means[i] = rng.uniform(-5.0, 5.0)
        scales[i] = rng.uniform(0.5, 2.0)

    # Piecewise-constant correlation matrix: split the run at every change boundary.
    boundaries = {0, steps}
    for change in params.changes:
        boundaries.update({change.start, min(change.end, steps)})
    for switch in params.switches:
        # Every step of a ramp has its own blend, so each gets its own segment.
        boundaries.update(
            min(t, steps) for t in range(switch.step, switch.step + switch.transition + 1)
        )
    cuts = sorted(boundaries)
    eps = np.empty((steps, n))
    for start, end in pairwise(cuts):
        eps[start:end] = z[start:end] @ _cholesky(_correlation_matrix(params, start)).T

    x = np.empty((steps, n))
    x[0] = eps[0]
    innovation = float(np.sqrt(1.0 - phi * phi))
    for t in range(1, steps):
        x[t] = phi * x[t - 1] + innovation * eps[t]

    t_index = np.arange(steps)[:, None]
    seasonal = params.seasonal_amplitude * np.sin(
        2.0 * np.pi * t_index / params.seasonal_period_steps + phases[None, :]
    )
    values = means[None, :] + scales[None, :] * (x + seasonal)

    context: npt.NDArray[np.float64] | None = None
    applied_switches: list[AppliedSwitch] = []
    if params.modes:
        mode_shift = np.array(
            [
                sum(w * params.modes[m].mean_shift for m, w in _mode_weights(params, t).items())
                for t in range(steps)
            ]
        )
        values = values + scales[None, :] * mode_shift[:, None]
        context = np.full(steps, float(params.initial_mode))
        current = params.initial_mode
        for switch in params.switches:
            context[switch.step :] = float(switch.mode)
            applied_switches.append(
                AppliedSwitch(switch.step, current, switch.mode, switch.transition)
            )
            current = switch.mode

    for spike in params.spikes:
        values[spike.step, spike.entity] += spike.magnitude * scales[spike.entity]
    for shift in params.level_shifts:
        values[shift.start : shift.end, shift.entity] += shift.magnitude * scales[shift.entity]

    applied = tuple(
        AppliedChange(
            a=change.a,
            b=change.b,
            start=change.start,
            end=change.end,
            rho_before=float(
                _correlation_matrix(params, change.start - 1)[change.a, change.b]
                if change.start > 0
                else _correlation_matrix(params, 0, with_changes=False)[change.a, change.b]
            ),
            rho_after=change.rho,
        )
        for change in params.changes
    )
    return SimulationOutput(
        values=values,
        applied_changes=applied,
        context=context,
        applied_switches=tuple(applied_switches),
    )
