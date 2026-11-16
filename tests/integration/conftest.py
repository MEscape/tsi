from __future__ import annotations

import os

import pytest
from sqlalchemy.engine import make_url

DEFAULT_TEST_DATABASE_URL = "postgresql+psycopg://tsi:tsi@localhost:5432/tsi_test"


@pytest.fixture(scope="session")
def test_database_url() -> str:
    """URL of the dedicated test database. Refuses to run against anything not named *_test."""
    url = os.environ.get("TSI_TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)
    database = make_url(url).database or ""
    if not database.endswith("_test"):
        raise RuntimeError(
            f"Refusing to run integration tests against database {database!r}: "
            "the name must end with '_test'."
        )
    return url
