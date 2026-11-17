"""Shared streaming plumbing for the baselines: row loop, step counting, alarm construction."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime, timedelta

import numpy as np
import numpy.typing as npt

from tsi.modules.detection.contracts.alarm import Alarm, AlarmKind
from tsi.shared.domain.model import Channel, ChannelRole, ObservationBatch

#: (kind, channel indices, score) produced for one row.
Hit = tuple[AlarmKind, tuple[int, ...], float]

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def to_utc(time: np.datetime64) -> datetime:
    nanoseconds = int(time.astype("datetime64[ns]").astype(np.int64))
    return _EPOCH + timedelta(microseconds=nanoseconds // 1000)


class StreamingDetector(ABC):
    """Processes rows one at a time, so the batch boundaries cannot influence the result.

    ``channels`` are the declarations of the stream's channels (a deployed detector knows them).
    Channels declared with the role ``context`` are handed to ``_process_row`` separately and are
    never the subject of an alarm; undeclared channels count as signals.
    """

    def __init__(self, detector_id: str, channels: Sequence[Channel] = ()) -> None:
        self._detector_id = detector_id
        self._roles = {channel.id: channel.role for channel in channels}
        self._channel_ids: tuple[str, ...] | None = None
        self._signal_index: npt.NDArray[np.intp] = np.empty(0, dtype=np.intp)
        self._context_index: npt.NDArray[np.intp] = np.empty(0, dtype=np.intp)
        self._signal_ids: tuple[str, ...] = ()
        self._n_seen = 0

    @property
    def detector_id(self) -> str:
        return self._detector_id

    @abstractmethod
    def config(self) -> Mapping[str, object]: ...

    @abstractmethod
    def _on_start(self, n_channels: int) -> None: ...

    @abstractmethod
    def _process_row(
        self, step: int, row: npt.NDArray[np.float64], context: npt.NDArray[np.float64]
    ) -> Iterable[Hit]:
        """``row``: the signal channels; ``context``: the context channels (possibly none).
        Channel indices in the returned hits refer to ``row``."""

    def update(self, batch: ObservationBatch) -> list[Alarm]:
        if self._channel_ids is None:
            self._channel_ids = batch.channel_ids
            roles = [self._roles.get(c, ChannelRole.SIGNAL) for c in batch.channel_ids]
            self._signal_index = np.array(
                [i for i, r in enumerate(roles) if r is ChannelRole.SIGNAL], dtype=np.intp
            )
            self._context_index = np.array(
                [i for i, r in enumerate(roles) if r is ChannelRole.CONTEXT], dtype=np.intp
            )
            self._signal_ids = tuple(batch.channel_ids[i] for i in self._signal_index)
            if self._signal_index.size == 0:
                raise ValueError("a stream needs at least one signal channel")
            self._on_start(int(self._signal_index.size))
        elif batch.channel_ids != self._channel_ids:
            raise ValueError("the channels of a stream must not change between batches")
        alarms: list[Alarm] = []
        for index in range(batch.n_rows):
            step = self._n_seen
            self._n_seen += 1
            row = batch.values[index]
            for kind, channels, score in self._process_row(
                step, row[self._signal_index], row[self._context_index]
            ):
                alarms.append(
                    Alarm(
                        detector_id=self._detector_id,
                        step=step,
                        time=to_utc(batch.times[index]),
                        kind=kind,
                        channels=tuple(self._signal_ids[c] for c in channels),
                        score=float(score),
                    )
                )
        return alarms
