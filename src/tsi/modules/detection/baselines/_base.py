"""Shared streaming plumbing for the baselines: row loop, step counting, alarm construction."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime, timedelta

import numpy as np
import numpy.typing as npt

from tsi.modules.detection.contracts.alarm import Alarm, AlarmKind
from tsi.shared.domain.model import ObservationBatch

#: (kind, channel indices, score) produced for one row.
Hit = tuple[AlarmKind, tuple[int, ...], float]

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def to_utc(time: np.datetime64) -> datetime:
    nanoseconds = int(time.astype("datetime64[ns]").astype(np.int64))
    return _EPOCH + timedelta(microseconds=nanoseconds // 1000)


class StreamingDetector(ABC):
    """Processes rows one at a time, so the batch boundaries cannot influence the result."""

    def __init__(self, detector_id: str) -> None:
        self._detector_id = detector_id
        self._channel_ids: tuple[str, ...] | None = None
        self._n_seen = 0

    @property
    def detector_id(self) -> str:
        return self._detector_id

    @abstractmethod
    def config(self) -> Mapping[str, object]: ...

    @abstractmethod
    def _on_start(self, n_channels: int) -> None: ...

    @abstractmethod
    def _process_row(self, step: int, row: npt.NDArray[np.float64]) -> Iterable[Hit]: ...

    def update(self, batch: ObservationBatch) -> list[Alarm]:
        if self._channel_ids is None:
            self._channel_ids = batch.channel_ids
            self._on_start(len(batch.channel_ids))
        elif batch.channel_ids != self._channel_ids:
            raise ValueError("the channels of a stream must not change between batches")
        alarms: list[Alarm] = []
        for index in range(batch.n_rows):
            step = self._n_seen
            self._n_seen += 1
            for kind, channels, score in self._process_row(step, batch.values[index]):
                alarms.append(
                    Alarm(
                        detector_id=self._detector_id,
                        step=step,
                        time=to_utc(batch.times[index]),
                        kind=kind,
                        channels=tuple(self._channel_ids[c] for c in channels),
                        score=float(score),
                    )
                )
        return alarms
