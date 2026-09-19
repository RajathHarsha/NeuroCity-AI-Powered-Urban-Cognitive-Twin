"""
NeuroCity Backend — Security Utilities
========================================
Handles:
    - Password hashing with bcrypt
    - JWT access token creation
    - JWT refresh token creation
    - JWT token decoding and verification
    - Token payload models

All authentication in the backend imports from this file.
Never import jose or passlib directly in routes — always use this module.

Compatible with:
    python-jose[cryptography]==3.3.0
    passlib[bcrypt]==1.7.4
    bcrypt==4.1.3
    Python 3.11
    Windows 11
"""

from datetime import datetime, timedelta, timezone
from typing import Optional, Any, Dict

from jose import jwt, JWTError
from passlib.context import CryptContext
from loguru import logger

from app.core.config import settings

# ── Password hashing ──────────────────────────────────────────────────────────
# bcrypt is the industry standard for password hashing.
# deprecated="auto" means old hashes are automatically upgraded on next login.
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    """
    Hash a plain-text password using bcrypt.

    Args:
        plain_password: The raw password from the user

    Returns:
        Bcrypt hash string (60 characters, starts with $2b$)
    """
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plain-text password against a stored bcrypt hash.

    Args:
        plain_password:  Raw password from login form
        hashed_password: Stored hash from database

    Returns:
        True if password matches, False otherwise
    """
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except ValueError:
        # Malformed or unrecognised hash -- a genuine "no match".
        return False
    except Exception as e:  # noqa: BLE001
        # Anything else is a CONFIGURATION fault, not a wrong password.
        # The common one is a passlib/bcrypt version mismatch:
        # passlib 1.7.4 reads bcrypt.__about__, removed in bcrypt 4.1+.
        #
        # This used to be swallowed by a bare `except Exception: return False`,
        # so a broken install presented as "every password is wrong" with
        # nothing in the logs. Fail closed, but say why.
        logger.error(
            f"Password verification error ({type(e).__name__}: {e}). "
            "This is a backend configuration fault, not a failed login. "
            "Check that bcrypt is pinned to <4.1 (see requirements.txt)."
        )
        return False


# ── JWT Token creation ────────────────────────────────────────────────────────

def create_access_token(
    subject: str,
    role: str,
    extra_claims: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Create a short-lived JWT access token.

    Access tokens are used in Authorization headers:
        Authorization: Bearer <token>

    They expire after JWT_ACCESS_TOKEN_EXPIRE_MINUTES (default 30 min).

    Args:
        subject:      User ID (UUID string) — stored in 'sub' claim
        role:         User role (admin/planner/viewer/emergency)
        extra_claims: Optional additional claims to include

    Returns:
        Signed JWT string
    """
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload: Dict[str, Any] = {
        "sub": str(subject),        # subject — user UUID
        "role": role,               # role for RBAC
        "type": "access",           # token type
        "exp": expire,              # expiry timestamp
        "iat": datetime.now(timezone.utc),  # issued at
    }

    if extra_claims:
        payload.update(extra_claims)

    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return token


def create_refresh_token(subject: str) -> str:
    """
    Create a long-lived JWT refresh token.

    Refresh tokens are stored securely by the client and used
    to get new access tokens without re-entering credentials.
    They expire after JWT_REFRESH_TOKEN_EXPIRE_DAYS (default 7 days).

    Args:
        subject: User ID (UUID string)

    Returns:
        Signed JWT string
    """
    expire = datetime.now(timezone.utc) + timedelta(
        days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS
    )

    payload: Dict[str, Any] = {
        "sub": str(subject),
        "type": "refresh",
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }

    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return token


# ── JWT Token decoding ────────────────────────────────────────────────────────

def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Decode and verify a JWT token.

    Verifies:
        - Signature (using JWT_SECRET_KEY)
        - Expiry (exp claim)
        - Algorithm (JWT_ALGORITHM)

    Args:
        token: Raw JWT string

    Returns:
        Dict of claims if valid, None if invalid or expired
    """
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return payload
    except JWTError as e:
        logger.debug(f"JWT decode failed: {e}")
        return None


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Decode an access token and verify it is of type 'access'.

    Args:
        token: Raw JWT string

    Returns:
        Claims dict if valid access token, None otherwise
    """
    payload = decode_token(token)
    if payload is None:
        return None
    if payload.get("type") != "access":
        logger.debug("Token is not an access token")
        return None
    return payload


def decode_refresh_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Decode a refresh token and verify it is of type 'refresh'.

    Args:
        token: Raw JWT string

    Returns:
        Claims dict if valid refresh token, None otherwise
    """
    payload = decode_token(token)
    if payload is None:
        return None
    if payload.get("type") != "refresh":
        logger.debug("Token is not a refresh token")
        return None
    return payload


if __name__ == "__main__":
    # Self-test
    print("Testing security utilities...")

    # Test password hashing
    plain = "TestPassword123!"
    hashed = hash_password(plain)
    assert hashed != plain
    assert verify_password(plain, hashed)
    assert not verify_password("WrongPassword", hashed)
    print("  Password hashing: PASSED")

    # Test access token
    token = create_access_token("test-user-uuid", "admin")
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "test-user-uuid"
    assert payload["role"] == "admin"
    assert payload["type"] == "access"
    print("  Access token: PASSED")

    # Test refresh token
    refresh = create_refresh_token("test-user-uuid")
    rpayload = decode_refresh_token(refresh)
    assert rpayload is not None
    assert rpayload["sub"] == "test-user-uuid"
    assert rpayload["type"] == "refresh"
    print("  Refresh token: PASSED")

    # Test wrong token type
    assert decode_refresh_token(token) is None   # access token != refresh token
    assert decode_access_token(refresh) is None  # refresh token != access token
    print("  Token type validation: PASSED")

    print("\nsecurity.py self-test PASSED")