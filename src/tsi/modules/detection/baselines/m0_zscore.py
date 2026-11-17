"""M0: per-channel z-score against an exponentially weighted mean and variance.

Established technique (reused). It looks at one channel at a time, so it is blind to changes in
the relationship between channels. That blindness is exactly what check E0b relies on.
Not implemented here: the seasonal-naive residual variant listed in the protocol.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass

import numpy as np
import numpy.typing as npt

from tsi.modules.detection.baselines._base import Hit, StreamingDetector
from tsi.shared.domain.model import Channel


@dataclass(frozen=True)
class ZScoreConfig:
    alpha: float = 0.02  # weight of the newest value in the exponential averages
    warmup: int = 200  # valid values per channel before scoring starts
    report_threshold: float = 3.0


class ChannelZScore(StreamingDetector):
    def __init__(
        self, config: ZScoreConfig | None = None, channels: Sequence[Channel] = ()
    ) -> None:
        super().__init__("m0-ewma-zscore", channels)
        self._config = config or ZScoreConfig()
        if not 0.0 < self._config.alpha < 1.0:
            raise ValueError("alpha must be in (0, 1)")
        self._mean = np.empty(0)
        self._var = np.empty(0)
        self._valid = np.empty(0, dtype=np.int64)

    def config(self) -> Mapping[str, object]:
        return {"detector": self.detector_id, **asdict(self._config)}

    def _on_start(self, n_channels: int) -> None:
        self._mean = np.zeros(n_channels)
        self._var = np.ones(n_channels)
        self._valid = np.zeros(n_channels, dtype=np.int64)

    def _process_row(
        self, step: int, row: npt.NDArray[np.float64], context: npt.NDArray[np.float64]
    ) -> Iterable[Hit]:
        config = self._config
        hits: list[Hit] = []
        for channel in np.flatnonzero(~np.isnan(row)):
            value = float(row[channel])
            if self._valid[channel] == 0:
                self._mean[channel] = value
            elif self._valid[channel] >= config.warmup:
                z = abs(value - self._mean[channel]) / float(np.sqrt(self._var[channel] + 1e-12))
                if z >= config.report_threshold:
                    hits.append(("channel", (int(channel),), z))
            delta = value - self._mean[channel]
            self._mean[channel] += config.alpha * delta
            self._var[channel] = (1.0 - config.alpha) * (
                self._var[channel] + config.alpha * delta * delta
            )
            self._valid[channel] += 1
        return hits
