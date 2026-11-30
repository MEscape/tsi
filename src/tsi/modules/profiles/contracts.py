"""Public contract for domain profiles (ADR-0008, ADR-0011, backlog U-01).

Profiles live outside the core: they supply domain-flavoured ScenarioSpecs, entity kinds, channel
metadata and optional plausibility validators without touching any detection or evaluation code.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from tsi.modules.simulation.contracts import ScenarioSpec
from tsi.shared.domain.model import ObservationBatch


@dataclass(frozen=True)
class DomainProfile:
    """Configuration-only domain adapter for cross-domain transfer experiments (E5 / RQ2)."""

    name: str
    entity_kind: str
    context_label: str
    step_seconds: int
    n_entities: int
    autocorrelation: float
    seasonal_amplitude: float
    seasonal_period_steps: int
    base_rho: float
    mode1_rho: float
    mean_shift: float
    fault_delta: float = -0.5
    plausibility_bounds: tuple[float, float] | None = None
    build_s2: Callable[[int], ScenarioSpec] | None = None
    build_s3a: Callable[[int], ScenarioSpec] | None = None
    build_c0: Callable[[int], ScenarioSpec] | None = None
    build_c1: Callable[[int], ScenarioSpec] | None = None

    def validate_batch(self, batch: ObservationBatch) -> list[str]:
        """Optional profile-level plausibility check (ADR-0008, backlog U-07)."""
        if self.plausibility_bounds is None:
            return []
        low, high = self.plausibility_bounds
        problems: list[str] = []
        for idx, cid in enumerate(batch.channel_ids):
            col = batch.values[:, idx]
            finite = col[~(col != col)]
            if finite.size and (float(finite.min()) < low or float(finite.max()) > high):
                problems.append(f"{cid}: values outside [{low}, {high}]")
        return problems
