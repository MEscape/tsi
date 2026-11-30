"""M2e: standalone VAR(1) residual-energy baseline for affine residual faults.

Complementary to relation-level correlation detectors (M2r, M2X, M3). Because Pearson residual
correlation is invariant to positive affine transforms, relation detectors are blind to pure
residual bias shifts, variance/noise inflation, and common-mode multiplicative scaling.

Kept strictly separate from M2X (per EGM design review & TSI matching/calibration contracts) so
channel-level residual energy alarms are scored and calibrated independently rather than polluting
relation Localisation F1 or mixing incompatible score scales under one scalar threshold.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass

import numpy as np
import numpy.typing as npt

from tsi.modules.detection.baselines._base import Hit, StreamingDetector
from tsi.modules.detection.baselines.m2x_varx import _fit_varx1
from tsi.modules.detection.domain.rolling import Matrix, RowBuffer
from tsi.shared.domain.model import Channel

_MAD_NORM = 0.6744897501960817


@dataclass(frozen=True)
class ResidualEnergyConfig:
    train_rows: int = 500
    window: int = 50
    stride: int = 5
    min_rows: int = 20
    ridge: float = 1e-4
    robust: bool = True
    report_threshold: float = 1.5  # rolling standardized RMS residual energy (>= 1.0 under H0)


class ResidualEnergyDeviation(StreamingDetector):
    """Per-channel rolling RMS standardized VAR(1) residual energy detector."""

    def __init__(
        self, config: ResidualEnergyConfig | None = None, channels: Sequence[Channel] = ()
    ) -> None:
        self._config = config or ResidualEnergyConfig()
        super().__init__("m2e-var-energy", channels)
        self._train = np.empty((0, 0))
        self._n_train = 0
        self._buf: RowBuffer | None = None
        self._a: Matrix | None = None
        self._c: Matrix | None = None
        self._res_med = np.empty(0)
        self._res_scale = np.empty(0)

    def config(self) -> Mapping[str, object]:
        return {"detector": self.detector_id, **asdict(self._config)}

    def _on_start(self, n_channels: int) -> None:
        self._train = np.empty((self._config.train_rows, n_channels))
        self._buf = RowBuffer(self._config.window + 1, n_channels)

    def _fit(self) -> None:
        cfg = self._config
        fitted = _fit_varx1(
            self._train, np.empty((cfg.train_rows, 0)), cfg.ridge, robust=cfg.robust
        )
        if fitted is None:
            raise ValueError("the training prefix has too few valid rows to fit M2e")
        a_mat, _, _, intercept, _ = fitted
        self._a = a_mat
        self._c = intercept
        res = self._train[1:] - self._train[:-1] @ a_mat.T - intercept[None, :]
        n_cols = self._train.shape[1]
        self._res_med = np.zeros(n_cols, dtype=np.float64)
        self._res_scale = np.ones(n_cols, dtype=np.float64)
        for j in range(n_cols):
            valid = res[:, j][~np.isnan(res[:, j])]
            if valid.size >= 10:
                med = float(np.median(valid))
                mad = float(np.median(np.abs(valid - med))) / _MAD_NORM
                self._res_med[j] = med
                self._res_scale[j] = mad if mad >= 1e-12 else max(float(np.std(valid)), 1e-12)

    def _process_row(
        self, step: int, row: npt.NDArray[np.float64], context: npt.NDArray[np.float64]
    ) -> Iterable[Hit]:
        cfg = self._config
        assert self._buf is not None
        if self._n_train < cfg.train_rows:
            self._train[self._n_train] = row
            self._n_train += 1
            self._buf.push(row)
            if self._n_train == cfg.train_rows:
                self._fit()
            return []
        self._buf.push(row)
        if (step + 1) % cfg.stride != 0 or self._buf.size < cfg.window + 1:
            return []
        assert self._a is not None
        assert self._c is not None
        win = self._buf.last(cfg.window + 1)
        res = win[1:] - win[:-1] @ self._a.T - self._c[None, :]
        z = (res - self._res_med[None, :]) / self._res_scale[None, :]
        hits: list[Hit] = []
        for j in range(z.shape[1]):
            col = z[:, j]
            valid = col[~np.isnan(col)]
            if valid.size < cfg.min_rows:
                continue
            rms = float(np.sqrt(np.mean(valid * valid)))
            if rms >= cfg.report_threshold:
                hits.append(("channel", (int(j),), rms))
        return hits
