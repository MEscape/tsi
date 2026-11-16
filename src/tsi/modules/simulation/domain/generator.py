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


@dataclass(frozen=True)
class AppliedChange:
    a: int
    b: int
    start: int
    end: int
    rho_before: float
    rho_after: float


@dataclass(frozen=True)
class SimulationOutput:
    values: npt.NDArray[np.float64]  # shape (n_steps, n_entities)
    applied_changes: tuple[AppliedChange, ...]


def _correlation_matrix(
    n: int,
    base: Sequence[tuple[int, int, float]],
    changes: Sequence[CorrelationChange],
    step: int,
) -> npt.NDArray[np.float64]:
    """The correlation matrix in force at ``step`` (later changes override earlier ones)."""
    matrix = np.eye(n)
    for a, b, rho in base:
        matrix[a, b] = matrix[b, a] = rho
    for change in changes:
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
    cuts = sorted(boundaries)
    eps = np.empty((steps, n))
    for start, end in pairwise(cuts):
        matrix = _correlation_matrix(n, params.base_correlations, params.changes, start)
        eps[start:end] = z[start:end] @ _cholesky(matrix).T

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
                _correlation_matrix(n, params.base_correlations, params.changes, change.start - 1)[
                    change.a, change.b
                ]
                if change.start > 0
                else _correlation_matrix(n, params.base_correlations, (), 0)[change.a, change.b]
            ),
            rho_after=change.rho,
        )
        for change in params.changes
    )
    return SimulationOutput(values=values, applied_changes=applied)
