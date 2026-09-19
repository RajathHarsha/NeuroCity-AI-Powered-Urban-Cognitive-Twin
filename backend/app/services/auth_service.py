"""
NeuroCity — Authentication Service
=====================================
Business logic for user authentication.

Handles:
    - User registration (create account + hash password)
    - User login (verify credentials + issue tokens)
    - Token refresh (verify refresh token + issue new access token)
    - Password change

Routers call these functions — never put DB logic in routers.
"""

from datetime import datetime, timezone
from typing import Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

from app.models.postgres.user import User
from app.schemas.user import UserCreate
from app.schemas.auth import TokenResponse
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
)
from app.core.config import settings


class AuthError(Exception):
    """Raised when authentication fails."""
    def __init__(self, message: str, status_code: int = 401):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


async def get_user_by_email(
    db: AsyncSession, email: str
) -> Optional[User]:
    """
    Fetch a user record from PostgreSQL by email address.

    Args:
        db:    Async SQLAlchemy session
        email: Email to look up

    Returns:
        User ORM object or None if not found
    """
    result = await db.execute(
        select(User).where(User.email == email.lower().strip())
    )
    return result.scalar_one_or_none()


async def get_user_by_id(
    db: AsyncSession, user_id: str
) -> Optional[User]:
    """
    Fetch a user by UUID.

    Args:
        db:      Async SQLAlchemy session
        user_id: UUID string

    Returns:
        User ORM object or None
    """
    result = await db.execute(
        select(User).where(User.id == user_id)
    )
    return result.scalar_one_or_none()


async def register_user(
    db: AsyncSession, user_data: UserCreate
) -> User:
    """
    Register a new user account.

    Steps:
        1. Check email is not already taken
        2. Hash the password
        3. Create User record
        4. Commit to database
        5. Return created user

    Args:
        db:        Async SQLAlchemy session
        user_data: UserCreate schema with email, password, role

    Returns:
        Created User ORM object

    Raises:
        AuthError: If email is already registered
    """
    # Check email uniqueness
    existing = await get_user_by_email(db, user_data.email)
    if existing:
        raise AuthError(
            f"Email '{user_data.email}' is already registered",
            status_code=409,
        )

    # ── PRIVILEGE ESCALATION FIX ─────────────────────────────────────
    # POST /auth/register is a PUBLIC endpoint, and UserCreate accepts a
    # caller-supplied `role` whose validator explicitly permits "admin".
    # Previously this value was written straight to the database, so anyone
    # on the internet could create an administrator account by posting
    # {"email": ..., "password": ..., "role": "admin"}.
    #
    # Self-service registration now always produces a viewer. Elevating a
    # user is an administrative action and goes through the admin-only
    # endpoint in app/api/v1/routers/users.py.
    requested_role = (user_data.role or "viewer").strip().lower()
    if requested_role != "viewer":
        logger.warning(
            f"Registration for {user_data.email} requested privileged role "
            f"{requested_role!r}; forcing \"viewer\". Role changes require an "
            "administrator."
        )

    user = User(
        email=user_data.email.lower().strip(),
        hashed_password=hash_password(user_data.password),
        full_name=user_data.full_name,
        role="viewer",
        city_code=user_data.city_code,
        is_active=True,
        is_verified=False,
        is_superuser=False,
    )

    db.add(user)
    await db.flush()   # get the UUID without committing yet
    await db.refresh(user)

    logger.info(f"New user registered: {user.email} (role={user.role})")
    return user


async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str,
) -> TokenResponse:
    """
    Authenticate a user with email + password.

    Steps:
        1. Look up user by email
        2. Check account is active
        3. Verify password against bcrypt hash
        4. Update last_login_at timestamp
        5. Issue access + refresh tokens
        6. Return TokenResponse

    Args:
        db:       Async SQLAlchemy session
        email:    User's email
        password: Plain-text password from login form

    Returns:
        TokenResponse with access_token, refresh_token, user info

    Raises:
        AuthError: If credentials are invalid or account is disabled
    """
    user = await get_user_by_email(db, email)

    if user is None:
        # Use same error as wrong password to prevent email enumeration
        raise AuthError("Invalid email or password", status_code=401)

    if not user.is_active:
        raise AuthError("Account is disabled. Contact your administrator.", status_code=403)

    if not verify_password(password, user.hashed_password):
        raise AuthError("Invalid email or password", status_code=401)

    # Update last login timestamp
    user.last_login_at = datetime.now(timezone.utc)
    await db.flush()

    # Create tokens
    access_token = create_access_token(
        subject=str(user.id),
        role=user.role,
    )
    refresh_token = create_refresh_token(subject=str(user.id))

    logger.info(f"User logged in: {user.email} (role={user.role})")

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_id=str(user.id),
        email=user.email,
        role=user.role,
    )


async def refresh_access_token(
    db: AsyncSession,
    refresh_token: str,
) -> TokenResponse:
    """
    Issue a new access token using a valid refresh token.

    Args:
        db:            Async SQLAlchemy session
        refresh_token: Valid refresh JWT string

    Returns:
        TokenResponse with new access_token

    Raises:
        AuthError: If refresh token is invalid, expired, or user not found
    """
    payload = decode_refresh_token(refresh_token)
    if payload is None:
        raise AuthError("Invalid or expired refresh token", status_code=401)

    user_id = payload.get("sub")
    if not user_id:
        raise AuthError("Invalid token payload", status_code=401)

    user = await get_user_by_id(db, user_id)
    if user is None:
        raise AuthError("User not found", status_code=401)

    if not user.is_active:
        raise AuthError("Account is disabled", status_code=403)

    # Issue new access token
    access_token = create_access_token(
        subject=str(user.id),
        role=user.role,
    )
    # Issue new refresh token (rotation — old one becomes invalid)
    new_refresh_token = create_refresh_token(subject=str(user.id))

    logger.info(f"Token refreshed for user: {user.email}")

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user_id=str(user.id),
        email=user.email,
        role=user.role,
    )


async def change_password(
    db: AsyncSession,
    user_id: str,
    current_password: str,
    new_password: str,
) -> None:
    """
    Change a user's password after verifying the current one.

    Args:
        db:               Async SQLAlchemy session
        user_id:          UUID of the user
        current_password: The user's current password
        new_password:     The desired new password

    Raises:
        AuthError: If current password is wrong or user not found
    """
    user = await get_user_by_id(db, user_id)
    if user is None:
        raise AuthError("User not found", status_code=404)

    if not verify_password(current_password, user.hashed_password):
        raise AuthError("Current password is incorrect", status_code=400)

    if len(new_password) < 8:
        raise AuthError("New password must be at least 8 characters", status_code=400)

    user.hashed_password = hash_password(new_password)
    await db.flush()

    logger.info(f"Password changed for user: {user.email}")