"""Domain-independent vocabulary shared by all modules (ADR-0008).

Standard library and NumPy only. Nothing here knows about a particular domain: ``kind`` strings
and channel ``metadata`` (units, bounds, groups) are supplied by profiles and never interpreted by
the core. Adding a type to this module needs an ADR amendment (ADR-0011).

An observation is one row-and-column cell of an :class:`ObservationBatch`; there is deliberately
no per-observation object, because the unit of exchange is the batch.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import IntEnum, StrEnum

import numpy as np
import numpy.typing as npt

__all__ = [
    "Channel",
    "ChannelRole",
    "Entity",
    "ObservationBatch",
    "ObservationStatus",
    "Relation",
    "RelationOrigin",
    "ValueType",
]


class ValueType(StrEnum):
    """How the values of a channel are to be read."""

    NUMERIC = "numeric"
    CATEGORICAL = "categorical"  # integer category codes, defined by the profile
    EVENT = "event"  # non-negative counts per row


class ChannelRole(StrEnum):
    """Whether a channel is observed behaviour or an exogenous condition (context)."""

    SIGNAL = "signal"
    CONTEXT = "context"


class ObservationStatus(IntEnum):
    """What a real source could report about a cell. Never a fault label (ADR-0008)."""

    OK = 0
    MISSING = 1


class RelationOrigin(StrEnum):
    DECLARED = "declared"  # known from outside, for example a topology
    ESTIMATED = "estimated"  # produced by a detector


def _require_identifier(name: str, value: str) -> None:
    if not value or any(character.isspace() for character in value):
        raise ValueError(f"{name} must be a non-empty string without whitespace")


def _require_utc(name: str, value: datetime | None) -> None:
    if value is None:
        return
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError(f"{name} must be a timezone-aware UTC datetime")


@dataclass(frozen=True, slots=True)
class Entity:
    """Anything observed or related. ``kind`` is an open string supplied by a profile."""

    id: str
    kind: str

    def __post_init__(self) -> None:
        _require_identifier("Entity.id", self.id)
        _require_identifier("Entity.kind", self.kind)


@dataclass(frozen=True, slots=True)
class Channel:
    """A stream an entity produces. Units, bounds and cadence are optional ``metadata``."""

    id: str
    entity_id: str
    value_type: ValueType
    role: ChannelRole = ChannelRole.SIGNAL
    group: str | None = None
    metadata: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        _require_identifier("Channel.id", self.id)
        _require_identifier("Channel.entity_id", self.entity_id)
        if self.group is not None:
            _require_identifier("Channel.group", self.group)
        keys = [key for key, _ in self.metadata]
        if len(set(keys)) != len(keys):
            raise ValueError("Channel.metadata keys must be unique")
        # Canonical order keeps equality and hashing independent of insertion order.
        object.__setattr__(self, "metadata", tuple(sorted(self.metadata)))

    def meta(self) -> dict[str, str]:
        return dict(self.metadata)


@dataclass(frozen=True, slots=True)
class Relation:
    """A link between two entities, possibly valid only during an interval (UTC)."""

    src: str
    dst: str
    kind: str
    directed: bool = True
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    origin: RelationOrigin = RelationOrigin.DECLARED

    def __post_init__(self) -> None:
        _require_identifier("Relation.src", self.src)
        _require_identifier("Relation.dst", self.dst)
        _require_identifier("Relation.kind", self.kind)
        if self.src == self.dst:
            raise ValueError("a relation must connect two different entities")
        _require_utc("Relation.valid_from", self.valid_from)
        _require_utc("Relation.valid_to", self.valid_to)
        if (
            self.valid_from is not None
            and self.valid_to is not None
            and self.valid_from >= self.valid_to
        ):
            raise ValueError("Relation.valid_from must be earlier than valid_to")


@dataclass(frozen=True, eq=False)
class ObservationBatch:
    """Rows are strictly increasing timestamps shared by all channels; columns are channels.

    * ``times``: ``datetime64[ns]``, interpreted as UTC.
    * ``values``: ``float64``. Numeric channels hold the reading, categorical channels an integer
      code, event channels a count. Cells whose status is MISSING hold NaN; all other cells are
      finite.
    * ``status``: ``uint8`` with :class:`ObservationStatus` codes.

    Arrays are copied and made read-only on construction.
    """

    channel_ids: tuple[str, ...]
    times: npt.NDArray[np.datetime64]
    values: npt.NDArray[np.float64]
    status: npt.NDArray[np.uint8]

    def __post_init__(self) -> None:
        for channel_id in self.channel_ids:
            _require_identifier("channel id", channel_id)
        if not self.channel_ids:
            raise ValueError("a batch needs at least one channel")
        if len(set(self.channel_ids)) != len(self.channel_ids):
            raise ValueError("channel ids must be unique")

        if np.asarray(self.times).dtype.kind != "M":
            raise ValueError("times must be a datetime64 array")
        times = np.array(self.times, dtype="datetime64[ns]", copy=True)
        values = np.array(self.values, dtype=np.float64, copy=True)
        status = np.array(self.status, dtype=np.uint8, copy=True)

        shape = (times.shape[0] if times.ndim == 1 else -1, len(self.channel_ids))
        if times.ndim != 1 or values.shape != shape or status.shape != shape:
            raise ValueError(
                f"times must be 1-D and values and status must have shape {shape}; "
                f"got times {times.shape}, values {values.shape}, status {status.shape}"
            )
        if times.shape[0] > 1 and not np.all(np.diff(times) > np.timedelta64(0, "ns")):
            raise ValueError("times must be strictly increasing")
        if not np.all(np.isin(status, [int(code) for code in ObservationStatus])):
            raise ValueError("status contains an unknown code")
        missing = status == ObservationStatus.MISSING
        if not np.array_equal(missing, np.isnan(values)):
            raise ValueError("a cell is NaN exactly when its status is MISSING")
        if not np.all(np.isfinite(values[~missing])):
            raise ValueError("present values must be finite")

        for array in (times, values, status):
            array.setflags(write=False)
        object.__setattr__(self, "times", times)
        object.__setattr__(self, "values", values)
        object.__setattr__(self, "status", status)

    @property
    def n_rows(self) -> int:
        return int(self.times.shape[0])

    @property
    def n_channels(self) -> int:
        return len(self.channel_ids)

    def slice(self, start: int, stop: int) -> ObservationBatch:
        """Rows ``[start, stop)`` as a new batch (arrays are copied)."""
        return ObservationBatch(
            self.channel_ids,
            self.times[start:stop],
            self.values[start:stop],
            self.status[start:stop],
        )

    def column(self, channel_id: str) -> npt.NDArray[np.float64]:
        """The (read-only) values of one channel."""
        try:
            index = self.channel_ids.index(channel_id)
        except ValueError:
            raise KeyError(channel_id) from None
        return self.values[:, index]
