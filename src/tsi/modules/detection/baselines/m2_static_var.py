"""M2: deviation from a static normal pattern of a first-order vector autoregression.

Adaptation of the idea behind GCAD (a single, static "normal" dependency pattern learned from
normal data and compared with recent behaviour); this is a linear stand-in, not a reimplementation.
The first ``train_rows`` rows are assumed to be normal.

Two variants share the machinery:

* ``coefficient``: score = change of the lagged cross-coefficients of a pair (Granger-style).
* ``residual``: score = change of the correlation between the one-step prediction residuals of a
  pair, with predictions made by the static model.

Rows containing NaN are left out; evaluation is skipped while the needed windows are incomplete.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt

from tsi.modules.detection.baselines._base import Hit, StreamingDetector
from tsi.modules.detection.domain.rolling import (
    Matrix,
    RowBuffer,
    correlation_matrix,
    fit_var1,
    var1_residuals,
)
from tsi.shared.domain.model import Channel

Variant = Literal["coefficient", "residual"]


@dataclass(frozen=True)
class StaticVarConfig:
    variant: Variant = "coefficient"
    train_rows: int = 500
    window: int = 200
    stride: int = 5
    min_rows: int = 50
    ridge: float = 1e-6
    report_threshold: float = 0.1


class StaticVarDeviation(StreamingDetector):
    def __init__(
        self, config: StaticVarConfig | None = None, channels: Sequence[Channel] = ()
    ) -> None:
        self._config = config or StaticVarConfig()
        ids = {"coefficient": "m2-var-coefficient", "residual": "m2r-var-residual"}
        super().__init__(ids[self._config.variant], channels)
        self._train = np.empty((0, 0))
        self._n_train = 0
        self._buffer: RowBuffer | None = None
        self._coefficients: Matrix | None = None
        self._reference_corr: Matrix | None = None

    def config(self) -> Mapping[str, object]:
        return {"detector": self.detector_id, **asdict(self._config)}

    def _on_start(self, n_channels: int) -> None:
        self._train = np.empty((self._config.train_rows, n_channels))
        self._buffer = RowBuffer(self._config.window + 1, n_channels)

    def _fit(self) -> None:
        config = self._config
        coefficients = fit_var1(self._train, config.ridge)
        if coefficients is None:
            raise ValueError("the training prefix has too few complete rows to fit the model")
        self._coefficients = coefficients
        if config.variant == "residual":
            self._reference_corr = correlation_matrix(
                var1_residuals(self._train, coefficients), config.min_rows
            )
            if self._reference_corr is None:
                raise ValueError("the training prefix gives no usable residual correlation")

    def _process_row(
        self, step: int, row: npt.NDArray[np.float64], context: npt.NDArray[np.float64]
    ) -> Iterable[Hit]:
        config, buffer = self._config, self._buffer
        assert buffer is not None
        if self._n_train < config.train_rows:
            self._train[self._n_train] = row
            self._n_train += 1
            buffer.push(row)
            if self._n_train == config.train_rows:
                self._fit()
            return []
        buffer.push(row)
        if (step + 1) % config.stride != 0 or buffer.size < config.window + 1:
            return []
        recent = buffer.last(config.window + 1)
        assert self._coefficients is not None
        if config.variant == "coefficient":
            current = fit_var1(recent, config.ridge)
            if current is None:
                return []
            delta = np.abs(current - self._coefficients)
            score = delta + delta.T  # both directions of a pair
        else:
            current_corr = correlation_matrix(
                var1_residuals(recent, self._coefficients), config.min_rows
            )
            assert self._reference_corr is not None
            if current_corr is None:
                return []
            score = np.abs(current_corr - self._reference_corr)
        hits: list[Hit] = []
        for i, j in zip(*np.triu_indices(score.shape[0], k=1), strict=True):
            if score[i, j] >= config.report_threshold:
                hits.append(("relation", (int(i), int(j)), float(score[i, j])))
        return hits
