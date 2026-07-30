"""
NeuroCity — Authentication Pydantic Schemas
=============================================
Request and response models for login, token refresh, and logout.
"""

from typing import Optional
from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    """
    Request body for POST /auth/login.
    Standard OAuth2 password flow fields.
    """
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """
    Response body for successful login or token refresh.
    Returns both access and refresh tokens.
    """
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int          # seconds until access token expires
    user_id: str
    email: str
    role: str


class RefreshRequest(BaseModel):
    """Request body for POST /auth/refresh."""
    refresh_token: str


class LogoutRequest(BaseModel):
    """Request body for POST /auth/logout."""
    refresh_token: Optional[str] = None


class PasswordChangeRequest(BaseModel):
    """Request body for POST /auth/change-password."""
    current_password: str
    new_password: str

    class Config:
        # Minimum length enforced at validation time
        pass


class MessageResponse(BaseModel):
    """Generic message response for operations that return no data."""
    message: str
    success: bool = True