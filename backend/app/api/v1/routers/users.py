"""
NeuroCity — Users Router (Admin Operations)
=============================================
Endpoints:
    GET    /api/v1/users           List all users (Admin only)
    GET    /api/v1/users/{id}      Get user by ID (Admin only)
    PATCH  /api/v1/users/{id}      Update user (Admin only)
    DELETE /api/v1/users/{id}      Deactivate user (Admin only)
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.postgres import get_db
from app.models.postgres.user import User
from app.core.dependencies import require_admin, PaginationParams
from app.schemas.user import UserResponse, UserUpdate
from app.schemas.common import PaginatedResponse
from app.services import get_all_users, get_user_by_id, update_user, delete_user

router = APIRouter(prefix="/users", tags=["Users (Admin)"])


@router.get("", summary="List all users (Admin only)")
async def list_users(
    pagination: PaginationParams = Depends(),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
) -> dict:
    """List all users. Admin role required."""
    users, total = await get_all_users(db, skip=pagination.skip, limit=pagination.limit)
    return {
        "total": total,
        "page": pagination.page,
        "page_size": pagination.page_size,
        "users": [UserResponse.model_validate(u) for u in users],
    }


@router.get("/{user_id}", response_model=UserResponse, summary="Get user by ID (Admin only)")
async def get_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
) -> UserResponse:
    user = await get_user_by_id(db, str(user_id))
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse.model_validate(user)


@router.patch("/{user_id}", response_model=UserResponse, summary="Update user (Admin only)")
async def update_user_route(
    user_id: uuid.UUID,
    update_data: UserUpdate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
) -> UserResponse:
    user = await update_user(db, str(user_id), update_data)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse.model_validate(user)


@router.delete("/{user_id}", response_model=dict, summary="Deactivate user (Admin only)")
async def deactivate_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
) -> dict:
    success = await delete_user(db, str(user_id))
    if not success:
        raise HTTPException(status_code=404, detail="User not found")
    return {"success": True, "message": "User deactivated"}