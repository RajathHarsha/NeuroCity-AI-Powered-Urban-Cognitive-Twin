"""
NeuroCity — Sensor ORM Model (PostgreSQL)
==========================================
Represents an IoT sensor deployed within a city zone.

Table: sensors

ENUM NOTE
---------
create_type=False on SAEnum: the enum type 'sensor_type_enum' is
created by Alembic migration 001_initial_schema.py. Setting
create_type=False tells SQLAlchemy NOT to issue CREATE TYPE at the
ORM level, preventing DuplicateObjectError on startup.

INDEX NOTE
----------
Indexes are created by Alembic. No standalone Index() objects here.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import (
    String,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Enum as SAEnum,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.db.postgres import Base

if TYPE_CHECKING:
    from app.models.postgres.zone import Zone


class Sensor(Base):
    """SQLAlchemy ORM model for the sensors table."""

    __tablename__ = "sensors"

    # ── Primary Key ──────────────────────────────────────────
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("uuid_generate_v4()"),
        comment="Unique sensor identifier",
    )

    # ── Foreign Key ───────────────────────────────────────────
    zone_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("zones.id", ondelete="CASCADE"),
        nullable=False,
        comment="Zone this sensor belongs to",
    )

    # ── Identity ──────────────────────────────────────────────
    station_code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        unique=True,
        comment="Unique station identifier e.g. TRAFFIC_ZONE_01",
    )
    sensor_type: Mapped[str] = mapped_column(
        SAEnum(
            "traffic",
            "air_quality",
            "crowd",
            "noise",
            "weather",
            name="sensor_type_enum",
            # create_type=False: Alembic already created this enum type.
            # Without this flag, SQLAlchemy issues CREATE TYPE again
            # and PostgreSQL raises DuplicateObjectError.
            create_type=False,
        ),
        nullable=False,
        comment="Category of sensor",
    )

    # ── Hardware ──────────────────────────────────────────────
    manufacturer: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Hardware manufacturer name",
    )
    model_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        comment="Hardware model number",
    )

    # ── Location ──────────────────────────────────────────────
    latitude: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Sensor latitude in decimal degrees",
    )
    longitude: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Sensor longitude in decimal degrees",
    )
    altitude_m: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        comment="Sensor altitude in metres above sea level",
    )

    # ── Status ────────────────────────────────────────────────
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether this sensor is currently active",
    )
    last_reading_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp of the most recent reading",
    )

    # ── Timestamps ────────────────────────────────────────────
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

    # ── Relationship ──────────────────────────────────────────
    zone: Mapped["Zone"] = relationship(
        "Zone",
        back_populates="sensors",
    )

    # ── Table Args ────────────────────────────────────────────
    # Indexes are created by Alembic migration 001_initial_schema.py.
    # Do not redeclare them here — that causes DuplicateTableError.
    __table_args__ = ()

    def __repr__(self) -> str:
        return (
            f"<Sensor id={self.id} "
            f"code={self.station_code!r} "
            f"type={self.sensor_type}>"
        )