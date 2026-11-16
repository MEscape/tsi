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
    """Pearson correlation between columns over the NaN-free rows of ``window``.

    Returns ``None`` when fewer than ``min_rows`` complete rows exist or a column is constant.
    """
    rows = complete_rows(window)
    if rows.shape[0] < min_rows:
        return None
    std = rows.std(axis=0)
    if np.any(std < 1e-12):
        return None
    return np.asarray(np.corrcoef(rows, rowvar=False), dtype=np.float64)


def fit_var1(window: Matrix, ridge: float) -> Matrix | None:
    """Least-squares ``A`` in ``x[t] = A x[t-1] + e[t]`` over consecutive NaN-free row pairs.

    Returns ``None`` when no row pair is complete.
    """
    previous, current = window[:-1], window[1:]
    ok = ~(np.isnan(previous).any(axis=1) | np.isnan(current).any(axis=1))
    if ok.sum() < window.shape[1] + 1:
        return None
    z, y = previous[ok], current[ok]
    gram = z.T @ z + ridge * np.eye(z.shape[1])
    solved: Matrix = np.linalg.solve(gram, z.T @ y).T
    return solved


def var1_residuals(window: Matrix, coefficients: Matrix) -> Matrix:
    """One-step residuals ``x[t] - A x[t-1]`` (NaN where either row has a NaN)."""
    residuals: Matrix = window[1:] - window[:-1] @ coefficients.T
    return residuals
