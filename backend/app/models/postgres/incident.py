"""
NeuroCity — Incident ORM Model (PostgreSQL)
============================================
Represents a city incident — either predicted by ML or confirmed by operators.

Table: incidents

ENUM NOTE
---------
create_type=False on all SAEnum columns: both 'incident_type_enum' and
'incident_status_enum' are created by Alembic migration 001. Setting
create_type=False prevents SQLAlchemy from issuing duplicate CREATE TYPE.

INDEX NOTE
----------
Indexes are created by Alembic. No standalone Index() objects here.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import (
    Float,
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
    from app.models.postgres.zone import Zone


class Incident(Base):
    """SQLAlchemy ORM model for the incidents table."""

    __tablename__ = "incidents"

    # ── Primary Key ──────────────────────────────────────────
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("uuid_generate_v4()"),
        comment="Unique incident identifier",
    )

    # ── Foreign Key ───────────────────────────────────────────
    zone_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("zones.id", ondelete="SET NULL"),
        nullable=True,
        comment="Zone where incident occurred (nullable — may be cross-zone)",
    )

    # ── Classification ────────────────────────────────────────
    incident_type: Mapped[str] = mapped_column(
        SAEnum(
            "accident",
            "flood",
            "protest",
            "construction",
            "festival",
            "sports_event",
            "infrastructure_failure",
            "congestion",
            "road_closure",
            name="incident_type_enum",
            # create_type=False: Alembic already created this enum type.
            create_type=False,
        ),
        nullable=False,
        comment="Category of incident",
    )
    severity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        comment="Severity level 1 (low) to 5 (critical)",
    )
    status: Mapped[str] = mapped_column(
        SAEnum(
            "predicted",
            "confirmed",
            "resolved",
            "false_alarm",
            name="incident_status_enum",
            # create_type=False: Alembic already created this enum type.
            create_type=False,
        ),
        nullable=False,
        server_default="predicted",
        comment="Current lifecycle status of the incident",
    )

    # ── Timestamps ────────────────────────────────────────────
    predicted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        comment="When the ML model first predicted this incident",
    )
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When an operator confirmed the incident",
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="When the incident was marked resolved",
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

    # ── Location ──────────────────────────────────────────────
    latitude: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True, comment="Incident latitude"
    )
    longitude: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True, comment="Incident longitude"
    )

    # ── ML Metadata ───────────────────────────────────────────
    ml_confidence: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        comment="ML model confidence score 0.0–1.0",
    )
    shap_values: Mapped[Optional[dict]] = mapped_column(
        JSONB,
        nullable=True,
        comment="SHAP feature importance values from the ML model",
    )

    # ── Narrative ─────────────────────────────────────────────
    description: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, comment="Auto-generated or operator description"
    )
    operator_notes: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True, comment="Notes added by city operators"
    )

    # ── Relationship ──────────────────────────────────────────
    zone: Mapped[Optional["Zone"]] = relationship(
        "Zone",
        back_populates="incidents",
    )

    # ── Table Args ────────────────────────────────────────────
    # Indexes are created by Alembic migration 001_initial_schema.py.
    __table_args__ = ()

    def __repr__(self) -> str:
        return (
            f"<Incident id={self.id} "
            f"type={self.incident_type} "
            f"severity={self.severity} "
            f"status={self.status}>"
        )