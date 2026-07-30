"""NeuroCity — FastAPI Dependencies
=================================
Reusable dependency functions injected into route handlers.

Auth tiers:
    get_current_user_optional  → None if no/invalid token  (public reads)
    get_current_user           → 401 if no/invalid token   (protected reads)
    get_current_active_user    → 401 if inactive           (standard writes)
    require_planner            → 403 if not planner/admin  (city ops)
    require_admin              → 403 if not admin          (system ops)
"""

from typing import Optional

from fastapi import Depends, HTTPException, status, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.postgres import get_db
from app.models.postgres.user import User, UserRole
from app.core.security import decode_access_token

# ─────────────────────────────────────────────────────────────
# Security schemes
# ─────────────────────────────────────────────────────────────

# STRICT — used by get_current_user (raises 401 automatically if no token)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

# OPTIONAL — auto_error=False means it returns None instead of raising 401
#             when Authorization header is missing or malformed
bearer_scheme = HTTPBearer(auto_error=False)


# ─────────────────────────────────────────────────────────────
# OPTIONAL auth — for public GET endpoints
# Returns User if valid token provided, None otherwise
# Never raises an exception
# ─────────────────────────────────────────────────────────────

async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    """
    Soft authentication — for read-only public endpoints.

    - If Authorization: Bearer <token> header is present and valid → return User
    - If header is missing → return None (no error)
    - If token is expired/invalid → return None (no error)
    - If user not found in DB → return None (no error)
    - If user is inactive → return None (no error)

    Usage:
        @router.get("/zones")
        async def list_zones(
            current_user: Optional[User] = Depends(get_current_user_optional)
        ):
            # current_user is None for unauthenticated requests
            # current_user is User for authenticated requests
    """
    # No Authorization header at all — anonymous request, that's fine
    if credentials is None:
        return None

    token = credentials.credentials

    # Decode token — returns payload dict or None if invalid/expired
    try:
        payload = decode_access_token(token)
    except Exception:
        # Any decode error → treat as unauthenticated, don't raise
        return None

    if payload is None:
        return None

    # Extract user identifier from token payload
    user_id: Optional[str] = payload.get("sub")
    if user_id is None:
        return None

    # Look up user in database
    try:
        result = await db.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalar_one_or_none()
    except Exception:
        return None

    if user is None:
        return None

    # Inactive users treated as unauthenticated for optional endpoints
    if not user.is_active:
        return None

    return user


# ─────────────────────────────────────────────────────────────
# STRICT auth — for protected endpoints
# Raises 401 if no valid token
# ─────────────────────────────────────────────────────────────

async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Strict authentication — raises 401 for any auth failure.
    Used by write endpoints and sensitive reads.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_access_token(token)
    except Exception:
        raise credentials_exception

    if payload is None:
        raise credentials_exception

    user_id: Optional[str] = payload.get("sub")
    if user_id is None:
        raise credentials_exception

    result = await db.execute(
        select(User).where(User.id == user_id)
    )
    user = result.scalar_one_or_none()

    if user is None:
        raise credentials_exception

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Extends get_current_user — also checks is_active flag."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )
    return current_user


# ─────────────────────────────────────────────────────────────
# ROLE-BASED auth — for admin/planner-only endpoints
# ─────────────────────────────────────────────────────────────

async def require_admin(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Only UserRole.ADMIN can proceed. Raises 403 otherwise."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return current_user


async def require_planner(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Only ADMIN or PLANNER can proceed. Raises 403 otherwise."""
    if current_user.role not in (UserRole.ADMIN, UserRole.PLANNER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Planner or Admin access required",
        )
    return current_user


async def require_emergency(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """ADMIN, PLANNER, or EMERGENCY role required."""
    allowed = (UserRole.ADMIN, UserRole.PLANNER, UserRole.EMERGENCY)
    if current_user.role not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Emergency operator access required",
        )
    return current_user


# ─────────────────────────────────────────────────────────────
# PAGINATION — reusable query params for list endpoints
# ─────────────────────────────────────────────────────────────

class PaginationParams:
    """
    Reusable pagination dependency.
    Usage: pagination: PaginationParams = Depends()
    """
    def __init__(
        self,
        skip: int = Query(0, ge=0, description="Number of items to skip"),
        limit: int = Query(50, ge=1, le=200, description="Max items to return"),
    ):
        self.skip = skip
        self.limit = limit