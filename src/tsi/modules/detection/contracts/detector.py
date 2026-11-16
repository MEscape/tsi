"""The detector port: stateful, causal, fed with batches in time order."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from tsi.modules.detection.contracts.alarm import Alarm
from tsi.shared.domain.model import ObservationBatch


class Detector(Protocol):
    """Contract for every detector, baseline or candidate.

    ``update`` consumes the next batch and returns the alarms for its rows. It must use only data
    seen so far (no look-ahead), and its output must not depend on how the stream is cut into
    batches. Both properties are tested for every implementation.
    """

    @property
    def detector_id(self) -> str: ...

    def config(self) -> Mapping[str, object]:
        """The parameters that define the detector, for the run manifest."""
        ...

    def update(self, batch: ObservationBatch) -> list[Alarm]: ...
