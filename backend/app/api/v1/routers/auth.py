"""
NeuroCity — Authentication Router
=====================================
Endpoints:
    POST /api/v1/auth/register       Register new account
    POST /api/v1/auth/login          Login and get tokens
    POST /api/v1/auth/refresh        Refresh access token
    POST /api/v1/auth/logout         Logout (client-side)
    POST /api/v1/auth/change-password  Change password
    GET  /api/v1/auth/me             Get current user profile

All endpoints except /register and /login require a valid JWT.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.db.postgres import get_db
from app.core.dependencies import get_current_active_user
from app.models.postgres.user import User
from app.schemas.user import UserCreate, UserResponse
from app.schemas.auth import (
    LoginRequest, TokenResponse, RefreshRequest,
    LogoutRequest, PasswordChangeRequest, MessageResponse,
)
from app.services.auth_service import (
    register_user,
    authenticate_user,
    refresh_access_token,
    change_password,
    AuthError,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
    description=(
        "Creates a new NeuroCity user account. "
        "Available roles: admin, planner, viewer, emergency. "
        "Default role is viewer."
    ),
)
async def register(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """
    Register a new user account.

    - **email**: Must be unique across all users
    - **password**: Minimum 8 characters
    - **role**: One of admin, planner, viewer, emergency (default: viewer)
    """
    try:
        user = await register_user(db, user_data)
        return UserResponse.model_validate(user)
    except AuthError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login and receive JWT tokens",
    description=(
        "Authenticate with email and password. "
        "Returns an access token (30 min) and refresh token (7 days)."
    ),
)
async def login(
    credentials: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """
    Login with email and password.

    Returns:
    - **access_token**: Use in Authorization: Bearer header
    - **refresh_token**: Store securely, use to get new access tokens
    - **token_type**: Always "bearer"
    - **expires_in**: Seconds until access token expires
    """
    try:
        token_response = await authenticate_user(
            db,
            credentials.email,
            credentials.password,
        )
        return token_response
    except AuthError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
    description="Exchange a valid refresh token for a new access token and refresh token.",
)
async def refresh(
    request: RefreshRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """
    Refresh an expired access token.

    - **refresh_token**: Your current refresh token
    - Returns new access token AND new refresh token (token rotation)
    """
    try:
        return await refresh_access_token(db, request.refresh_token)
    except AuthError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout",
    description=(
        "Logout the current session. "
        "Since JWTs are stateless, the client must discard the tokens. "
        "Future phases will add server-side token blacklisting via Redis."
    ),
)
async def logout(
    request: LogoutRequest,
    current_user: User = Depends(get_current_active_user),
) -> MessageResponse:
    """
    Logout the current user.

    The client must delete the stored tokens after calling this endpoint.
    The access token will remain valid until it naturally expires (30 min).
    """
    logger.info(f"User logged out: {current_user.email}")
    return MessageResponse(
        message="Logged out successfully. Please delete your tokens.",
        success=True,
    )


@router.post(
    "/change-password",
    response_model=MessageResponse,
    summary="Change password",
)
async def change_user_password(
    request: PasswordChangeRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """
    Change the current user's password.

    - **current_password**: Must match the stored password
    - **new_password**: Minimum 8 characters
    """
    try:
        await change_password(
            db,
            str(current_user.id),
            request.current_password,
            request.new_password,
        )
        return MessageResponse(message="Password changed successfully")
    except AuthError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
    description="Returns the profile of the currently authenticated user.",
)
async def get_me(
    current_user: User = Depends(get_current_active_user),
) -> UserResponse:
    """
    Get the profile of the currently authenticated user.

    Requires: Any valid access token (all roles)
    """
    return UserResponse.model_validate(current_user)