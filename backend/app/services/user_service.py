"""
NeuroCity — User Service
===========================
Business logic for user management (admin operations).
"""

from typing import List, Optional
import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from loguru import logger

from app.models.postgres.user import User
from app.schemas.user import UserUpdate
from app.core.security import hash_password


async def get_all_users(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 50,
) -> tuple[List[User], int]:
    """
    Get paginated list of all users.

    Args:
        db:    Database session
        skip:  Number of records to skip
        limit: Maximum records to return

    Returns:
        Tuple of (list of User objects, total count)
    """
    # Total count
    count_result = await db.execute(select(func.count(User.id)))
    total = count_result.scalar_one()

    # Paginated users
    result = await db.execute(
        select(User)
        .order_by(User.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    users = result.scalars().all()

    return list(users), total


async def get_user_by_id(db: AsyncSession, user_id: str) -> Optional[User]:
    """Get a single user by UUID."""
    result = await db.execute(
        select(User).where(User.id == user_id)
    )
    return result.scalar_one_or_none()


async def update_user(
    db: AsyncSession,
    user_id: str,
    update_data: UserUpdate,
) -> Optional[User]:
    """
    Update user fields.

    Args:
        db:          Database session
        user_id:     UUID of user to update
        update_data: Fields to update

    Returns:
        Updated User or None if not found
    """
    user = await get_user_by_id(db, user_id)
    if user is None:
        return None

    update_dict = update_data.model_dump(exclude_unset=True)
    for field, value in update_dict.items():
        setattr(user, field, value)

    await db.flush()
    await db.refresh(user)
    logger.info(f"User updated: {user.email} — fields: {list(update_dict.keys())}")
    return user


async def delete_user(db: AsyncSession, user_id: str) -> bool:
    """
    Soft-delete a user by setting is_active=False.
    We never hard-delete users to preserve audit trail.

    Returns:
        True if user was found and deactivated, False if not found
    """
    user = await get_user_by_id(db, user_id)
    if user is None:
        return False

    user.is_active = False
    await db.flush()
    logger.warning(f"User deactivated: {user.email}")
    return True