from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from typing import Any

import pytest
import structlog

from tsi.shared.infrastructure.structured_logging import configure_logging, get_logger


@pytest.fixture(autouse=True)
def restore_logging() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)
    structlog.reset_defaults()
    structlog.contextvars.clear_contextvars()


def _json_lines(output: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in output.splitlines() if line.strip()]


def test_emits_json_with_event_level_logger_and_utc_timestamp(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(level="INFO", json_logs=True)

    get_logger("tsi.test").info("telemetry_normalized", device_id="d-1", value=21.5)

    (line,) = _json_lines(capsys.readouterr().out)
    assert line["event"] == "telemetry_normalized"
    assert line["level"] == "info"
    assert line["logger"] == "tsi.test"
    assert line["device_id"] == "d-1"
    assert line["value"] == 21.5
    assert line["timestamp"].endswith("Z")


def test_bound_context_such_as_correlation_id_is_added_to_every_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(level="INFO", json_logs=True)
    structlog.contextvars.bind_contextvars(correlation_id="corr-123")

    get_logger("tsi.test").info("first")
    get_logger("tsi.test").info("second")

    lines = _json_lines(capsys.readouterr().out)
    assert [line["correlation_id"] for line in lines] == ["corr-123", "corr-123"]


def test_standard_library_loggers_share_the_same_pipeline(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging(level="INFO", json_logs=True)

    logging.getLogger("third.party").warning("hello from stdlib")

    (line,) = _json_lines(capsys.readouterr().out)
    assert line["event"] == "hello from stdlib"
    assert line["level"] == "warning"
    assert line["logger"] == "third.party"


def test_level_filters_lower_severity_messages(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="WARNING", json_logs=True)

    log = get_logger("tsi.test")
    log.info("hidden")
    log.warning("shown")

    assert [line["event"] for line in _json_lines(capsys.readouterr().out)] == ["shown"]


def test_configuring_twice_does_not_duplicate_output(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", json_logs=True)
    configure_logging(level="INFO", json_logs=True)

    get_logger("tsi.test").info("once")

    assert len(_json_lines(capsys.readouterr().out)) == 1


def test_exceptions_are_rendered_into_the_event(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", json_logs=True)

    try:
        raise ValueError("boom")
    except ValueError:
        get_logger("tsi.test").exception("failed")

    (line,) = _json_lines(capsys.readouterr().out)
    assert "ValueError: boom" in line["exception"]


def test_console_mode_is_human_readable(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", json_logs=False)

    get_logger("tsi.test").info("plain_event")

    out = capsys.readouterr().out
    assert "plain_event" in out
    assert not out.lstrip().startswith("{")
