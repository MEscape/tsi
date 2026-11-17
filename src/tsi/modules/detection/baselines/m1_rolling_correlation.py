"""M1: change of the pairwise correlation between a recent window and an older reference window.

Established technique (reused); the simplest relation detector. The reference follows the data, so
a permanent change is flagged while the recent window moves away from the reference and then fades.
Rows containing NaN are left out of both windows.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass

import numpy as np
import numpy.typing as npt

from tsi.modules.detection.baselines._base import Hit, StreamingDetector
from tsi.modules.detection.domain.rolling import RowBuffer, correlation_matrix
from tsi.shared.domain.model import Channel


@dataclass(frozen=True)
class RollingCorrelationConfig:
    window: int = 100  # recent rows
    reference: int = 400  # older rows that end where the recent window starts
    stride: int = 5  # evaluate every ``stride`` rows
    min_rows: int = 50  # complete rows required in each window
    report_threshold: float = 0.15  # absolute correlation change


class RollingCorrelationChange(StreamingDetector):
    def __init__(
        self, config: RollingCorrelationConfig | None = None, channels: Sequence[Channel] = ()
    ) -> None:
        super().__init__("m1-rolling-correlation", channels)
        self._config = config or RollingCorrelationConfig()
        self._buffer: RowBuffer | None = None

    def config(self) -> Mapping[str, object]:
        return {"detector": self.detector_id, **asdict(self._config)}

    def _on_start(self, n_channels: int) -> None:
        self._buffer = RowBuffer(self._config.window + self._config.reference, n_channels)

    def _process_row(
        self, step: int, row: npt.NDArray[np.float64], context: npt.NDArray[np.float64]
    ) -> Iterable[Hit]:
        config, buffer = self._config, self._buffer
        assert buffer is not None
        buffer.push(row)
        needed = config.window + config.reference
        if buffer.size < needed or (step + 1) % config.stride != 0:
            return []
        rows = buffer.last(needed)
        reference = correlation_matrix(rows[: config.reference], config.min_rows)
        recent = correlation_matrix(rows[config.reference :], config.min_rows)
        if reference is None or recent is None:
            return []
        change = np.abs(recent - reference)
        hits: list[Hit] = []
        for i, j in zip(*np.triu_indices(change.shape[0], k=1), strict=True):
            if change[i, j] >= config.report_threshold:
                hits.append(("relation", (int(i), int(j)), float(change[i, j])))
        return hits
