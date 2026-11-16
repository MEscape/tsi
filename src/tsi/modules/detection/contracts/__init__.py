"""Public contracts of detection: alarms and the detector port."""

from tsi.modules.detection.contracts.alarm import Alarm, AlarmKind
from tsi.modules.detection.contracts.detector import Detector

__all__ = ["Alarm", "AlarmKind", "Detector"]
