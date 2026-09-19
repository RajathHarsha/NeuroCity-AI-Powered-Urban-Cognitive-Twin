"""
Tests for production configuration safety.

These guard the finding that every deployment without a .env file signed JWTs
with a secret committed to this repository, which let anyone forge an admin
token.
"""

import pytest
from pydantic import ValidationError

from app.core.config import WEAK_SECRETS, Settings

STRONG = "x" * 48


def make(**overrides) -> Settings:
    base = {
        "APP_ENV": "production",
        "DEBUG": False,
        "SECRET_KEY": STRONG,
        "JWT_SECRET_KEY": STRONG,
        # Do not read a developer's real .env during tests.
        "_env_file": None,
    }
    base.update(overrides)
    return Settings(**base)


def test_production_accepts_strong_config():
    s = make()
    assert s.IS_PRODUCTION
    assert s.DOCS_ENABLED is False


@pytest.mark.parametrize("weak", sorted(w for w in WEAK_SECRETS if w))
def test_production_rejects_known_placeholder_secrets(weak):
    with pytest.raises((ValidationError, ValueError)):
        make(JWT_SECRET_KEY=weak)


def test_production_rejects_short_secret():
    with pytest.raises((ValidationError, ValueError)):
        make(SECRET_KEY="tooshort")


def test_production_rejects_debug_true():
    with pytest.raises((ValidationError, ValueError)):
        make(DEBUG=True)


def test_production_rejects_wildcard_cors_with_credentials():
    with pytest.raises((ValidationError, ValueError)):
        make(BACKEND_CORS_ORIGINS=["*"])


def test_development_is_permissive():
    """Local development must not require ceremony."""
    s = Settings(APP_ENV="development", _env_file=None)
    assert not s.IS_PRODUCTION
    assert s.DOCS_ENABLED is True


def test_default_secrets_are_random_per_process(monkeypatch):
    """
    Defaults must not be a fixed published string. Two independently
    constructed Settings objects should not share a generated secret.

    conftest.py exports JWT_SECRET_KEY so the rest of the suite has a stable
    one, so it has to be removed here to observe the default_factory at all.
    """
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.delenv("SECRET_KEY", raising=False)

    a = Settings(APP_ENV="development", _env_file=None)
    b = Settings(APP_ENV="development", _env_file=None)
    assert a.JWT_SECRET_KEY != b.JWT_SECRET_KEY
    assert a.JWT_SECRET_KEY not in WEAK_SECRETS


def test_docs_can_be_forced_on():
    s = make(ENABLE_DOCS=True)
    assert s.DOCS_ENABLED is True
