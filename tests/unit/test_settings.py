from __future__ import annotations

import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from tsi.bootstrap.settings import Settings

VALID_URL = "postgresql+psycopg://user:s3cret@localhost:5432/tsi"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """No TSI_* variables and no .env file from the developer's machine leak into these tests."""
    for key in [k for k in os.environ if k.startswith("TSI_")]:
        monkeypatch.delenv(key)
    monkeypatch.chdir(tmp_path)


def test_defaults_when_only_the_database_url_is_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TSI_DATABASE_URL", VALID_URL)

    settings = Settings()

    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.log_json is False
    assert settings.require_database_url().get_secret_value() == VALID_URL


def test_values_are_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TSI_DATABASE_URL", VALID_URL)
    monkeypatch.setenv("TSI_ENVIRONMENT", "production")
    monkeypatch.setenv("TSI_LOG_LEVEL", "WARNING")
    monkeypatch.setenv("TSI_LOG_JSON", "true")

    settings = Settings()

    assert (settings.environment, settings.log_level, settings.log_json) == (
        "production",
        "WARNING",
        True,
    )


def test_values_are_read_from_a_dotenv_file(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(f"TSI_DATABASE_URL={VALID_URL}\nTSI_DB_PORT=5999\n")

    settings = Settings()

    assert settings.require_database_url().get_secret_value() == VALID_URL


def test_the_database_url_is_optional_for_the_research_core() -> None:
    settings = Settings()

    assert settings.database_url is None


def test_requiring_a_missing_database_url_fails_clearly() -> None:
    with pytest.raises(RuntimeError, match="TSI_DATABASE_URL"):
        Settings().require_database_url()


def test_unknown_log_level_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TSI_DATABASE_URL", VALID_URL)
    monkeypatch.setenv("TSI_LOG_LEVEL", "LOUD")

    with pytest.raises(ValidationError):
        Settings()


def test_non_postgres_url_is_rejected_without_leaking_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TSI_DATABASE_URL", "mysql://user:hunter2@localhost/db")

    with pytest.raises(ValidationError) as error:
        Settings()

    assert "hunter2" not in str(error.value)


def test_credentials_do_not_appear_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TSI_DATABASE_URL", VALID_URL)

    assert "s3cret" not in repr(Settings())


def test_settings_are_immutable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TSI_DATABASE_URL", VALID_URL)
    settings = Settings()

    with pytest.raises(ValidationError):
        settings.log_level = "DEBUG"  # type: ignore[misc]
