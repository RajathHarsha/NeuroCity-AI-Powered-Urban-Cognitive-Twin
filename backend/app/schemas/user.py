"""
NeuroCity — User Pydantic Schemas
====================================
Request and response models for user management.
"""

import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator


class UserBase(BaseModel):
    """Fields shared by all user schemas."""
    email: EmailStr
    full_name: Optional[str] = None
    role: str = "viewer"
    city_code: Optional[str] = None


class UserCreate(UserBase):
    """
    Schema for POST /auth/register request body.
    Password must be at least 8 characters.
    """
    password: str = Field(..., min_length=8, description="Minimum 8 characters")

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        allowed = {"admin", "planner", "viewer", "emergency"}
        if v not in allowed:
            raise ValueError(f"Role must be one of: {allowed}")
        return v

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        return v


class UserUpdate(BaseModel):
    """Schema for PATCH /users/{id} request body. All fields optional."""
    full_name: Optional[str] = None
    role: Optional[str] = None
    city_code: Optional[str] = None
    is_active: Optional[bool] = None


class UserResponse(BaseModel):
    """
    Schema for user data returned in API responses.
    Never includes hashed_password.
    """
    id: uuid.UUID
    email: str
    full_name: Optional[str] = None
    role: str
    city_code: Optional[str] = None
    is_active: bool
    is_verified: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class UserInDB(UserBase):
    """
    Internal schema that includes hashed password.
    Used inside services only — never returned in API response.
    """
    id: uuid.UUID
    hashed_password: str
    is_active: bool
    is_verified: bool
    is_superuser: bool

    model_config = {"from_attributes": True}