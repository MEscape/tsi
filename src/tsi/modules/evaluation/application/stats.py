"""Bootstrap confidence intervals and paired comparison statistics (protocol section 2)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from tsi.modules.evaluation.domain.matching import calibration_error

__all__ = [
    "BootstrapSummary",
    "bootstrap_ci",
    "calibration_error",
    "paired_difference_ci",
    "pooled_ratio_ci",
]


@dataclass(frozen=True)
class BootstrapSummary:
    mean: float
    ci_low: float
    ci_high: float
    n: int


def bootstrap_ci(
    values: Sequence[float], *, n_resamples: int = 10_000, seed: int = 0
) -> BootstrapSummary:
    """Mean and 95% percentile bootstrap confidence interval over seeds."""
    arr = np.asarray(values, dtype=np.float64)
    if arr.size == 0:
        raise ValueError("values must not be empty")
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, arr.size, size=(n_resamples, arr.size))
    means = arr[draws].mean(axis=1)
    return BootstrapSummary(
        mean=float(arr.mean()),
        ci_low=float(np.quantile(means, 0.025)),
        ci_high=float(np.quantile(means, 0.975)),
        n=int(arr.size),
    )


def paired_difference_ci(
    candidate: Sequence[float],
    baseline: Sequence[float],
    *,
    n_resamples: int = 10_000,
    seed: int = 0,
) -> BootstrapSummary:
    """Paired per-seed difference ``candidate - baseline`` with 95% bootstrap CI."""
    a = np.asarray(candidate, dtype=np.float64)
    b = np.asarray(baseline, dtype=np.float64)
    if a.shape != b.shape or a.size == 0:
        raise ValueError("candidate and baseline must be non-empty sequences of equal length")
    return bootstrap_ci((a - b).tolist(), n_resamples=n_resamples, seed=seed)


def pooled_ratio_ci(
    numerator: Sequence[int | float],
    denominator: Sequence[int | float],
    *,
    n_resamples: int = 10_000,
    seed: int = 0,
) -> BootstrapSummary:
    """Pooled ratio ``sum(numerator) / sum(denominator)`` with 95% bootstrap CI over seeds."""
    num = np.asarray(numerator, dtype=np.float64)
    den = np.asarray(denominator, dtype=np.float64)
    if num.shape != den.shape or num.size == 0 or float(den.sum()) <= 0.0:
        raise ValueError("numerator and denominator must match in length with positive total")
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, num.size, size=(n_resamples, num.size))
    boot_den = den[draws].sum(axis=1)
    boot_num = num[draws].sum(axis=1)
    valid = boot_den > 0.0
    ratios = boot_num[valid] / boot_den[valid]
    return BootstrapSummary(
        mean=float(num.sum() / den.sum()),
        ci_low=float(np.quantile(ratios, 0.025)),
        ci_high=float(np.quantile(ratios, 0.975)),
        n=int(num.size),
    )
