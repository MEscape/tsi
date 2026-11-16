from __future__ import annotations

import numpy as np
import pytest

from tsi.modules.detection.domain.rolling import (
    RowBuffer,
    complete_rows,
    correlation_matrix,
    fit_var1,
    var1_residuals,
)


class TestRowBuffer:
    def test_returns_the_most_recent_rows_oldest_first(self) -> None:
        buffer = RowBuffer(capacity=3, n_columns=1)
        for value in range(10):
            buffer.push(np.array([float(value)]))

        assert buffer.size == 3
        assert buffer.last(3)[:, 0].tolist() == [7.0, 8.0, 9.0]
        assert buffer.last(1)[:, 0].tolist() == [9.0]

    def test_a_partly_filled_buffer_holds_what_it_has(self) -> None:
        buffer = RowBuffer(capacity=5, n_columns=2)
        buffer.push(np.array([1.0, 2.0]))

        assert buffer.size == 1
        assert buffer.last(1).tolist() == [[1.0, 2.0]]

    def test_asking_for_more_rows_than_held_fails(self) -> None:
        buffer = RowBuffer(capacity=3, n_columns=1)
        buffer.push(np.array([1.0]))

        with pytest.raises(ValueError, match="cannot return"):
            buffer.last(2)

    def test_survives_many_wraps_without_losing_order(self) -> None:
        buffer = RowBuffer(capacity=4, n_columns=1)
        for value in range(1000):
            buffer.push(np.array([float(value)]))

        assert buffer.last(4)[:, 0].tolist() == [996.0, 997.0, 998.0, 999.0]

    def test_rejects_invalid_sizes(self) -> None:
        with pytest.raises(ValueError, match="positive"):
            RowBuffer(0, 1)


class TestStatistics:
    def test_complete_rows_drops_rows_with_nan(self) -> None:
        window = np.array([[1.0, 2.0], [np.nan, 3.0], [4.0, 5.0]])

        assert complete_rows(window).tolist() == [[1.0, 2.0], [4.0, 5.0]]

    def test_correlation_matrix_of_correlated_columns(self) -> None:
        rng = np.random.default_rng(0)
        a = rng.standard_normal(2000)
        window = np.column_stack([a, 0.9 * a + np.sqrt(1 - 0.81) * rng.standard_normal(2000)])

        result = correlation_matrix(window, min_rows=50)

        assert result is not None
        assert result[0, 1] == pytest.approx(0.9, abs=0.03)

    def test_correlation_matrix_is_none_for_too_few_rows_or_constant_columns(self) -> None:
        assert correlation_matrix(np.ones((10, 2)), min_rows=5) is None
        assert correlation_matrix(np.random.default_rng(0).standard_normal((3, 2)), 5) is None

    def test_fit_var1_recovers_known_coefficients(self) -> None:
        rng = np.random.default_rng(1)
        truth = np.array([[0.5, 0.2], [0.0, 0.7]])
        x = np.zeros((5000, 2))
        for t in range(1, 5000):
            x[t] = truth @ x[t - 1] + 0.1 * rng.standard_normal(2)

        fitted = fit_var1(x, ridge=1e-9)

        assert fitted is not None
        assert np.allclose(fitted, truth, atol=0.03)

    def test_fit_var1_skips_incomplete_pairs_and_gives_up_without_data(self) -> None:
        window = np.full((5, 3), np.nan)

        assert fit_var1(window, ridge=1e-6) is None

    def test_residuals_vanish_for_a_noise_free_linear_system(self) -> None:
        truth = np.array([[0.9, 0.0], [0.1, 0.8]])
        x = np.zeros((50, 2))
        x[0] = [1.0, -1.0]
        for t in range(1, 50):
            x[t] = truth @ x[t - 1]

        assert np.allclose(var1_residuals(x, truth), 0.0, atol=1e-12)
