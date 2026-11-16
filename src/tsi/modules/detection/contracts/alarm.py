"""The output of a detector: scored candidate alarms."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

AlarmKind = Literal["channel", "relation"]


@dataclass(frozen=True, slots=True)
class Alarm:
    """A detector's statement that a channel (one id) or a relation (two ids) looks abnormal.

    ``score`` is the detector's own deviation measure; larger means more abnormal. Detectors report
    every candidate above a loose ``report_threshold``; the operating threshold is chosen by the
    evaluation side (docs/experiments/evaluation_protocol.md). ``step`` counts rows since the
    detector started (zero-based).
    """

    detector_id: str
    step: int
    time: datetime
    kind: AlarmKind
    channels: tuple[str, ...]
    score: float

    def __post_init__(self) -> None:
        expected = 1 if self.kind == "channel" else 2
        if len(self.channels) != expected:
            raise ValueError(f"a {self.kind} alarm names {expected} channel(s)")
        if self.step < 0:
            raise ValueError("step must not be negative")
