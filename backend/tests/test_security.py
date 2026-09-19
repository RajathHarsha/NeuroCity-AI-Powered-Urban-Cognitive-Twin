"""
Tests for JWT handling and password hashing.

Every test here corresponds to a defect found in the audit. They are
regression tests, not coverage filler.
"""

import time

import pytest

from app.core import security


# ─────────────────────────────────────────────────────────────
# Password hashing
# ─────────────────────────────────────────────────────────────

def test_password_roundtrip():
    hashed = security.hash_password("CorrectHorseBattery1!")
    assert hashed != "CorrectHorseBattery1!"
    assert security.verify_password("CorrectHorseBattery1!", hashed)


def test_password_rejects_wrong_value():
    hashed = security.hash_password("CorrectHorseBattery1!")
    assert not security.verify_password("wrong", hashed)


def test_password_hashes_are_salted():
    """Two hashes of the same password must differ."""
    a = security.hash_password("same-password")
    b = security.hash_password("same-password")
    assert a != b


def test_verify_password_handles_garbage_hash():
    """A malformed stored hash must return False, never raise."""
    assert not security.verify_password("anything", "not-a-bcrypt-hash")


def test_bcrypt_backend_is_actually_working():
    """
    Guards the passlib/bcrypt incompatibility.

    passlib 1.7.4 reads `bcrypt.__about__`, removed in bcrypt 4.1+. With an
    unpinned bcrypt this raises internally, gets swallowed, and presents as
    'every login is wrong'. If this test fails, check the bcrypt pin.
    """
    hashed = security.hash_password("probe-password")
    assert hashed.startswith("$2"), f"not a bcrypt hash: {hashed[:8]!r}"
    assert security.verify_password("probe-password", hashed), (
        "bcrypt backend is broken - check that bcrypt is pinned <4.1"
    )


# ─────────────────────────────────────────────────────────────
# JWT
# ─────────────────────────────────────────────────────────────

def test_access_token_roundtrip():
    token = security.create_access_token("user-123", "planner")
    claims = security.decode_access_token(token)
    assert claims is not None
    assert claims["sub"] == "user-123"
    assert claims["role"] == "planner"
    assert claims["type"] == "access"


def test_refresh_token_roundtrip():
    token = security.create_refresh_token("user-123")
    claims = security.decode_refresh_token(token)
    assert claims is not None
    assert claims["sub"] == "user-123"
    assert claims["type"] == "refresh"


def test_token_types_are_not_interchangeable():
    """
    A refresh token must not be usable as an access token.

    Without this, a stolen refresh token authenticates API calls directly
    instead of only being exchangeable at /auth/refresh.
    """
    access = security.create_access_token("u", "viewer")
    refresh = security.create_refresh_token("u")
    assert security.decode_refresh_token(access) is None
    assert security.decode_access_token(refresh) is None


def test_tampered_token_is_rejected():
    token = security.create_access_token("user-123", "viewer")
    header, payload, sig = token.split(".")
    # Flip the last character of the signature.
    bad_sig = sig[:-1] + ("A" if sig[-1] != "A" else "B")
    assert security.decode_token(f"{header}.{payload}.{bad_sig}") is None


def test_token_signed_with_other_secret_is_rejected():
    """The classic forgery attempt: sign with a guessed/leaked default."""
    from jose import jwt

    forged = jwt.encode(
        {"sub": "attacker", "role": "admin", "type": "access", "exp": time.time() + 600},
        "dev-secret-key-change-in-production-must-be-64-chars-minimum",
        algorithm="HS256",
    )
    assert security.decode_access_token(forged) is None


def test_expired_token_is_rejected(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "JWT_ACCESS_TOKEN_EXPIRE_MINUTES", -1)
    token = security.create_access_token("user-123", "viewer")
    assert security.decode_access_token(token) is None


def test_garbage_token_is_rejected():
    for bad in ("", "abc", "a.b.c", "....", "null"):
        assert security.decode_token(bad) is None


@pytest.mark.parametrize("alg", ["none", "None"])
def test_alg_none_token_is_rejected(alg):
    """
    The `alg: none` downgrade attack.

    python-jose is configured with an explicit algorithm allowlist, so an
    unsigned token must not validate.
    """
    import base64
    import json

    def b64(d: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()

    header = b64({"alg": alg, "typ": "JWT"})
    payload = b64({"sub": "attacker", "role": "admin", "type": "access"})
    assert security.decode_token(f"{header}.{payload}.") is None
