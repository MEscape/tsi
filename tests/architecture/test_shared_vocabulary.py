"""Guard against silent growth of the shared vocabulary (ADR-0008, ADR-0011)."""

from __future__ import annotations

from tsi.shared.domain import model

APPROVED_PUBLIC_NAMES = frozenset(
    {
        "Channel",
        "ChannelRole",
        "Entity",
        "ObservationBatch",
        "ObservationStatus",
        "Relation",
        "RelationOrigin",
        "ValueType",
    }
)


def test_shared_vocabulary_contains_exactly_the_approved_types() -> None:
    """Adding a type to the shared kernel needs an ADR amendment and an edit to this list."""
    assert frozenset(model.__all__) == APPROVED_PUBLIC_NAMES
