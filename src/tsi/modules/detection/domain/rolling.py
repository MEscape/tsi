"""Pure building blocks for streaming statistics (NumPy only)."""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

Matrix = npt.NDArray[np.float64]


class RowBuffer:
    """Keeps the most recent ``capacity`` rows of a stream with amortised O(1) appends."""

    def __init__(self, capacity: int, n_columns: int) -> None:
        if capacity < 1 or n_columns < 1:
            raise ValueError("capacity and n_columns must be positive")
        self._capacity = capacity
        self._data: Matrix = np.empty((2 * capacity, n_columns))
        self._count = 0

    def push(self, row: Matrix) -> None:
        if self._count == 2 * self._capacity:
            self._data[: self._capacity] = self._data[self._capacity :]
            self._count = self._capacity
        self._data[self._count] = row
        self._count += 1

    @property
    def size(self) -> int:
        return min(self._count, self._capacity)

    def last(self, n: int) -> Matrix:
        """The most recent ``n`` rows, oldest first (a view; do not modify)."""
        if not 0 <= n <= self.size:
            raise ValueError(f"cannot return {n} rows from a buffer holding {self.size}")
        return self._data[self._count - n : self._count]


def complete_rows(window: Matrix) -> Matrix:
    """Rows of ``window`` without any NaN."""
    return window[~np.isnan(window).any(axis=1)]


def correlation_matrix(window: Matrix, min_rows: int) -> Matrix | None:
    """Pearson correlation between columns of ``window``.

    Uses a fast complete-matrix path when no NaNs exist (bit-for-bit identical to ``np.corrcoef``).
    When NaNs are present, computes pairwise-complete Pearson correlations so missing values in
    one channel do not discard observations of other pairs (backlog D-13). Pairs with fewer than
    ``min_rows`` valid observations or constant values hold ``NaN``; returns ``None`` if no pair
    is computable.
    """
    n_rows, n_cols = window.shape
    if n_rows < min_rows:
        return None
    if not np.isnan(window).any():
        std = window.std(axis=0)
        if np.all(std >= 1e-12):
            return np.asarray(np.corrcoef(window, rowvar=False), dtype=np.float64)
        # Some (not all) columns are constant (e.g. a single stuck sensor): compute valid pairs
        # among active columns and leave constant columns as NaN instead of failing the whole run.
        active = std >= 1e-12
        if int(active.sum()) < 2:
            return None
        corr = np.full((n_cols, n_cols), np.nan, dtype=np.float64)
        np.fill_diagonal(corr, 1.0)
        sub = np.asarray(np.corrcoef(window[:, active], rowvar=False), dtype=np.float64)
        idx = np.flatnonzero(active)
        corr[np.ix_(idx, idx)] = sub
        return corr

    corr = np.full((n_cols, n_cols), np.nan, dtype=np.float64)
    np.fill_diagonal(corr, 1.0)
    finite = ~np.isnan(window)
    any_pair = False
    for i in range(n_cols):
        fi = finite[:, i]
        for j in range(i + 1, n_cols):
            ok = fi & finite[:, j]
            if int(ok.sum()) < min_rows:
                continue
            xi = window[ok, i]
            xj = window[ok, j]
            si = float(xi.std())
            sj = float(xj.std())
            if si < 1e-12 or sj < 1e-12:
                continue
            r = float(np.mean((xi - xi.mean()) * (xj - xj.mean())) / (si * sj))
            r = float(np.clip(r, -1.0, 1.0))
            corr[i, j] = corr[j, i] = r
            any_pair = True
    return corr if any_pair else None


def _col_means(window: Matrix) -> npt.NDArray[np.float64]:
    """Column-wise finite means (0.0 for all-NaN columns)."""
    finite = ~np.isnan(window)
    counts = finite.sum(axis=0)
    totals = np.where(finite, window, 0.0).sum(axis=0)
    return np.asarray(np.where(counts > 0, totals / np.maximum(counts, 1), 0.0), dtype=np.float64)


def fit_var1(window: Matrix, ridge: float) -> Matrix | None:
    """Least-squares ``A`` in ``x[t] = A x[t-1] + e[t]``.

    Fast path over consecutive NaN-free pairs when enough complete pairs exist. Under heavy
    missingness (fewer than ``n_channels + 1`` complete pairs), falls back to per-target ridge
    regression with in-window column-mean imputation for missing off-target predictors while
    requiring each target channel to be observed at both ``t-1`` and ``t``.
    """
    previous, current = window[:-1], window[1:]
    n_cols = window.shape[1]
    ok = ~(np.isnan(previous).any(axis=1) | np.isnan(current).any(axis=1))
    min_complete = max(n_cols + 1, min(window.shape[0] // 2, 5 * n_cols))
    if int(ok.sum()) >= min_complete:
        z, y = previous[ok], current[ok]
        gram = z.T @ z + ridge * np.eye(n_cols)
        solved: Matrix = np.linalg.solve(gram, z.T @ y).T
        return solved

    # Per-target NaN-tolerant fallback for high missingness (S6 / E3).
    means = _col_means(window)
    prev_imp = np.where(np.isnan(previous), means[None, :], previous)
    coeffs = np.zeros((n_cols, n_cols), dtype=np.float64)
    any_fitted = False
    for j in range(n_cols):
        valid = ~np.isnan(current[:, j]) & ~np.isnan(previous[:, j])
        if int(valid.sum()) < n_cols + 1:
            continue
        z_j = prev_imp[valid]
        y_j = current[valid, j]
        gram = z_j.T @ z_j + max(ridge, 1e-4) * np.eye(n_cols)
        coeffs[j] = np.linalg.solve(gram, z_j.T @ y_j)
        any_fitted = True
    return coeffs if any_fitted else None


def var1_residuals(window: Matrix, coefficients: Matrix) -> Matrix:
    """One-step residuals ``x[t] - A x[t-1]``.

    Fast path when ``window`` is NaN-free. When NaNs are present, causally fills missing lags in
    ``x[t-1]`` with a one-step damped carry-forward from ``x[t-2]`` (falling back to in-window
    column means), while keeping residual ``(t, j)`` as ``NaN`` whenever ``x[t, j]`` itself is
    missing. This preserves causal pair coverage at ``(1 - p)^2`` instead of ``(1 - p)^4`` under
    missingness ``p`` (scenario S6 / E3).
    """
    if not np.isnan(window).any():
        residuals: Matrix = window[1:] - window[:-1] @ coefficients.T
        return residuals
    means = _col_means(window)
    diag = np.clip(np.diag(coefficients), -0.99, 0.99)
    prev = window[:-1].copy()
    n_prev = prev.shape[0]
    for t in range(n_prev):
        miss = np.isnan(prev[t])
        if np.any(miss):
            if t > 0:
                prev[t, miss] = means[miss] + diag[miss] * (prev[t - 1, miss] - means[miss])
            else:
                prev[t, miss] = means[miss]
    res = window[1:] - prev @ coefficients.T
    res[np.isnan(window[1:])] = np.nan
    return np.asarray(res, dtype=np.float64)
