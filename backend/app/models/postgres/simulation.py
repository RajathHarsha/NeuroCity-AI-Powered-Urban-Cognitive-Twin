"""
NeuroCity — Simulation ORM Model (PostgreSQL)
==============================================
Represents a what-if scenario simulation run by a city planner.

Table: simulations

ENUM NOTE
---------
create_type=False on SAEnum: 'simulation_status_enum' is created by
Alembic migration 001. Setting create_type=False prevents duplicate
CREATE TYPE errors on startup.

INDEX NOTE
----------
Indexes are created by Alembic. No standalone Index() objects here.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import (
    String,
    Integer,
    DateTime,
    ForeignKey,
    Text,
    Enum as SAEnum,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB

from app.db.postgres import Base

if TYPE_CHECKING:
    from app.models.postgres.user import User


class Simulation(Base):
    """SQLAlchemy ORM model for the simulations table."""

    __tablename__ = "simulations"

    # ── Primary Key ──────────────────────────────────────────
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("uuid_generate_v4()"),
        comment="Unique simulation identifier",
    )

    # ── Foreign Key ───────────────────────────────────────────
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        comment="User who created this simulation run",
    )

    # ── Identity ──────────────────────────────────────────────
    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        comment="Human-readable simulation name",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Description of the simulation scenario",
    )

    # ── Scenario & Results ────────────────────────────────────
    scenario_json: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Input scenario parameters as JSON",
    )
    result_json: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Simulation output results as JSON",
    )
    llm_narrative: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="LLM-generated narrative summary of results",
    )

    # ── Status ────────────────────────────────────────────────
    status: Mapped[str] = mapped_column(
        SAEnum(
            "pending",
            "running",
            "completed",
            "failed",
            name="simulation_status_enum",
            # create_type=False: Alembic already created this enum type.
            create_type=False,
        ),
        nullable=False,
        server_default="pending",
        comment="Lifecycle status of the simulation run",
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Error message if status is 'failed'",
    )
    duration_sec: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="How long the simulation took in seconds",
    )

    # ── Timestamps ────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the simulation finished (success or failure)",
    )

    # ── Relationship ──────────────────────────────────────────
    creator: Mapped[Optional["User"]] = relationship(
        "User",
        back_populates="simulations",
    )

    # ── Table Args ────────────────────────────────────────────
    # Indexes are created by Alembic migration 001_initial_schema.py.
    __table_args__ = ()

    def __repr__(self) -> str:
        return (
            f"<Simulation id={self.id} "
            f"name={self.name!r} "
            f"status={self.status}>"
        )