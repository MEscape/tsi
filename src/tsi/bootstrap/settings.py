"""Environment-based application settings."""

from __future__ import annotations

from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DATABASE_SCHEME = "postgresql+psycopg://"


class Settings(BaseSettings):
    """Application settings, read from ``TSI_*`` environment variables (and ``.env``)."""

    model_config = SettingsConfigDict(
        env_prefix="TSI_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        # Validation errors must never echo raw input: the database URL contains credentials.
        hide_input_in_errors=True,
    )

    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_json: bool = False
    # Optional: the research core (simulation, detection, evaluation) needs no database (ADR-0009).
    database_url: SecretStr | None = None

    @field_validator("database_url")
    @classmethod
    def _require_psycopg_postgres_url(cls, value: SecretStr | None) -> SecretStr | None:
        # The message deliberately never includes the URL: it contains credentials.
        if value is not None and not value.get_secret_value().startswith(_DATABASE_SCHEME):
            raise ValueError(f"must be a PostgreSQL URL starting with {_DATABASE_SCHEME!r}")
        return value

    def require_database_url(self) -> SecretStr:
        """Return the database URL, or fail clearly for code paths that need persistence."""
        if self.database_url is None:
            raise RuntimeError("TSI_DATABASE_URL is not set but this operation needs a database")
        return self.database_url
