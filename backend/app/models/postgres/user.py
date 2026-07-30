"""
NeuroCity — User ORM Model (PostgreSQL)
=========================================
Represents a NeuroCity platform user.

Table: users

ENUM NOTE
---------
create_type=False on SAEnum: 'user_role_enum' is created by Alembic
migration 001. Setting create_type=False prevents duplicate CREATE TYPE.

INDEX NOTE
----------
Indexes are created by Alembic. No standalone Index() objects here.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import (
    String,
    Boolean,
    DateTime,
    Enum as SAEnum,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.db.postgres import Base

if TYPE_CHECKING:
    from app.models.postgres.simulation import Simulation


class UserRole:
    """
    Valid role strings for the User.role column.

    Defined as a plain class (not enum.Enum) so that values can be
    used directly as strings in queries and seeds without .value access.

    These strings MUST match the values in the 'user_role_enum' PostgreSQL
    enum type created by Alembic migration 001_initial_schema.py.
    """
    ADMIN     = "admin"
    PLANNER   = "planner"
    VIEWER    = "viewer"
    EMERGENCY = "emergency"


class User(Base):
    """SQLAlchemy ORM model for the users table."""

    __tablename__ = "users"

    # ── Primary Key ──────────────────────────────────────────
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("uuid_generate_v4()"),
        comment="Unique user identifier",
    )

    # ── Credentials ───────────────────────────────────────────
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
        comment="User's email address — must be unique",
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        comment="bcrypt-hashed password",
    )

    # ── Profile ───────────────────────────────────────────────
    full_name: Mapped[Optional[str]] = mapped_column(
        String(200),
        nullable=True,
        comment="User's full display name",
    )
    avatar_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        comment="URL to user's avatar image",
    )

    # ── Role ──────────────────────────────────────────────────
    role: Mapped[str] = mapped_column(
        SAEnum(
            "admin",
            "planner",
            "viewer",
            "emergency",
            name="user_role_enum",
            # create_type=False: Alembic already created this enum type.
            # Without this, SQLAlchemy issues CREATE TYPE again on startup
            # and PostgreSQL raises DuplicateObjectError.
            create_type=False,
        ),
        nullable=False,
        server_default="viewer",
        comment="User's access role",
    )

    # ── City Context ──────────────────────────────────────────
    city_code: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
        comment="City code the user is assigned to (e.g. MUM, DEL)",
    )

    # ── Flags ─────────────────────────────────────────────────
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether the user account is active",
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Whether the user's email has been verified",
    )
    is_superuser: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
        comment="Whether the user has superuser privileges",
    )

    # ── Timestamps ────────────────────────────────────────────
    last_login_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Most recent successful login timestamp",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # ── Relationships ─────────────────────────────────────────
    simulations: Mapped[List["Simulation"]] = relationship(
        "Simulation",
        back_populates="creator",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    # ── Table Args ────────────────────────────────────────────
    # Indexes are created by Alembic migration 001_initial_schema.py.
    __table_args__ = ()

    def __repr__(self) -> str:
        return (
            f"<User id={self.id} "
            f"email={self.email!r} "
            f"role={self.role}>"
        )