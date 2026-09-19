"""
Shared pytest fixtures.

These tests deliberately avoid requiring a live PostgreSQL/Mongo/Redis stack:
CI should be able to catch regressions without docker-compose. Tests that
genuinely need a database are marked `@pytest.mark.integration` and skipped
unless NEUROCITY_TEST_DB is set.
"""

import os
import sys
from pathlib import Path

import pytest

# Make `app.*` importable the same way uvicorn does (rooted at backend/).
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Force a known-good configuration before app.core.config is imported.
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DEBUG", "false")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-definitely-long-enough-1234")
os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-that-is-long-enough-5678")


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "integration: requires a live database (set NEUROCITY_TEST_DB)"
    )


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture
def requires_db():
    if not os.getenv("NEUROCITY_TEST_DB"):
        pytest.skip("NEUROCITY_TEST_DB not set; skipping database-backed test")
