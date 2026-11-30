"""Domain configuration and adapters (generic, smart city, automotive, IT).

Imported only by bootstrap and experiments (ADR-0011).
"""

from tsi.modules.profiles.contracts import DomainProfile
from tsi.modules.profiles.domains import (
    ALL_PROFILES,
    AUTOMOTIVE_PROFILE,
    GENERIC_PROFILE,
    IT_INFRA_PROFILE,
    SMART_CITY_PROFILE,
)

__all__ = [
    "ALL_PROFILES",
    "AUTOMOTIVE_PROFILE",
    "GENERIC_PROFILE",
    "IT_INFRA_PROFILE",
    "SMART_CITY_PROFILE",
    "DomainProfile",
]
