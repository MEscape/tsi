from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import numpy as np
import pytest

from tsi.shared.domain.model import (
    Channel,
    ChannelRole,
    Entity,
    ObservationBatch,
    ObservationStatus,
    Relation,
    RelationOrigin,
    ValueType,
)

NAN = float("nan")


def times(n: int) -> np.ndarray:
    return np.datetime64("2026-01-01T00:00:00", "ns") + np.arange(n) * np.timedelta64(1, "s")


def batch(
    values: list[list[float]] | None = None,
    status: list[list[int]] | None = None,
    channel_ids: tuple[str, ...] = ("a", "b"),
    time_values: np.ndarray | None = None,
) -> ObservationBatch:
    values = values if values is not None else [[1.0, 2.0], [3.0, 4.0]]
    status = status if status is not None else [[0] * len(row) for row in values]
    return ObservationBatch(
        channel_ids=channel_ids,
        times=time_values if time_values is not None else times(len(values)),
        values=np.array(values, dtype=np.float64),
        status=np.array(status, dtype=np.uint8),
    )


class TestEntity:
    def test_holds_its_fields(self) -> None:
        entity = Entity(id="road-7", kind="road_segment")

        assert (entity.id, entity.kind) == ("road-7", "road_segment")

    @pytest.mark.parametrize(("id_", "kind"), [("", "k"), ("a b", "k"), ("a", ""), ("a", "k k")])
    def test_rejects_empty_or_whitespace_identifiers(self, id_: str, kind: str) -> None:
        with pytest.raises(ValueError, match="Entity"):
            Entity(id=id_, kind=kind)

    def test_is_immutable(self) -> None:
        entity = Entity(id="a", kind="k")

        with pytest.raises(AttributeError):
            entity.kind = "other"  # type: ignore[misc]


class TestChannel:
    def test_defaults_to_a_signal_without_metadata(self) -> None:
        channel = Channel(id="c", entity_id="e", value_type=ValueType.NUMERIC)

        assert channel.role is ChannelRole.SIGNAL
        assert channel.group is None
        assert channel.meta() == {}

    def test_metadata_is_canonically_ordered(self) -> None:
        first = Channel("c", "e", ValueType.NUMERIC, metadata=(("unit", "K"), ("max", "400")))
        second = Channel("c", "e", ValueType.NUMERIC, metadata=(("max", "400"), ("unit", "K")))

        assert first == second
        assert hash(first) == hash(second)
        assert first.meta() == {"max": "400", "unit": "K"}

    def test_rejects_duplicate_metadata_keys(self) -> None:
        with pytest.raises(ValueError, match="unique"):
            Channel("c", "e", ValueType.NUMERIC, metadata=(("unit", "K"), ("unit", "C")))

    def test_rejects_a_blank_group(self) -> None:
        with pytest.raises(ValueError, match="group"):
            Channel("c", "e", ValueType.NUMERIC, group="")

    def test_context_channels_are_channels_with_a_role(self) -> None:
        channel = Channel("temp", "district-1", ValueType.NUMERIC, role=ChannelRole.CONTEXT)

        assert channel.role is ChannelRole.CONTEXT


class TestRelation:
    def test_declared_and_directed_by_default(self) -> None:
        relation = Relation(src="a", dst="b", kind="adjacent_to")

        assert relation.directed is True
        assert relation.origin is RelationOrigin.DECLARED

    def test_rejects_a_self_relation(self) -> None:
        with pytest.raises(ValueError, match="different entities"):
            Relation(src="a", dst="a", kind="k")

    def test_rejects_naive_datetimes(self) -> None:
        with pytest.raises(ValueError, match="UTC"):
            Relation(src="a", dst="b", kind="k", valid_from=datetime(2026, 1, 1))

    def test_rejects_non_utc_offsets(self) -> None:
        local = datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=2)))

        with pytest.raises(ValueError, match="UTC"):
            Relation(src="a", dst="b", kind="k", valid_to=local)

    def test_rejects_an_empty_or_reversed_interval(self) -> None:
        start = datetime(2026, 1, 2, tzinfo=UTC)

        with pytest.raises(ValueError, match="earlier"):
            Relation(src="a", dst="b", kind="k", valid_from=start, valid_to=start)


class TestObservationBatch:
    def test_exposes_shape_and_columns(self) -> None:
        b = batch([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]])

        assert (b.n_rows, b.n_channels) == (3, 2)
        assert b.column("b").tolist() == [2.0, 4.0, 6.0]

    def test_arrays_are_read_only(self) -> None:
        b = batch()

        with pytest.raises(ValueError, match="read-only"):
            b.values[0, 0] = 9.0

    def test_later_changes_to_the_inputs_do_not_alter_the_batch(self) -> None:
        source = np.array([[1.0, 2.0], [3.0, 4.0]])
        b = ObservationBatch(("a", "b"), times(2), source, np.zeros((2, 2), dtype=np.uint8))

        source[0, 0] = 99.0

        assert b.values[0, 0] == 1.0

    def test_missing_cells_are_nan_with_missing_status(self) -> None:
        b = batch([[1.0, NAN], [3.0, 4.0]], [[0, 1], [0, 0]])

        assert b.status[0, 1] == ObservationStatus.MISSING
        assert np.isnan(b.values[0, 1])

    def test_an_empty_batch_is_allowed(self) -> None:
        b = ObservationBatch(("a",), times(0), np.empty((0, 1)), np.empty((0, 1), dtype=np.uint8))

        assert b.n_rows == 0

    def test_rejects_a_nan_without_missing_status(self) -> None:
        with pytest.raises(ValueError, match="MISSING"):
            batch([[1.0, NAN], [3.0, 4.0]])

    def test_rejects_a_missing_status_without_nan(self) -> None:
        with pytest.raises(ValueError, match="MISSING"):
            batch([[1.0, 2.0], [3.0, 4.0]], [[0, 1], [0, 0]])

    def test_rejects_infinite_values(self) -> None:
        with pytest.raises(ValueError, match="finite"):
            batch([[1.0, float("inf")], [3.0, 4.0]])

    def test_rejects_unknown_status_codes(self) -> None:
        with pytest.raises(ValueError, match="status"):
            batch(status=[[0, 2], [0, 0]])

    def test_rejects_a_shape_mismatch(self) -> None:
        with pytest.raises(ValueError, match="shape"):
            batch(channel_ids=("a", "b", "c"))

    @pytest.mark.parametrize("offsets", [[0, 0], [1, 0]])
    def test_rejects_times_that_do_not_strictly_increase(self, offsets: list[int]) -> None:
        base = np.datetime64("2026-01-01T00:00:00", "ns")
        bad = base + np.array(offsets) * np.timedelta64(1, "s")

        with pytest.raises(ValueError, match="strictly increasing"):
            batch(time_values=bad)

    def test_rejects_times_that_are_not_datetimes(self) -> None:
        with pytest.raises(ValueError, match="datetime64"):
            batch(time_values=np.array([0.0, 1.0]))

    def test_rejects_duplicate_or_missing_channel_ids(self) -> None:
        with pytest.raises(ValueError, match="unique"):
            batch(channel_ids=("a", "a"))
        with pytest.raises(ValueError, match="at least one"):
            ObservationBatch((), times(0), np.empty((0, 0)), np.empty((0, 0), dtype=np.uint8))

    def test_unknown_column_raises_key_error(self) -> None:
        with pytest.raises(KeyError):
            batch().column("zzz")
