"""
NeuroCity — Zone ORM Model (PostgreSQL)
=========================================
Represents a geographic zone within the city.
Each zone is a polygon on the map with associated metadata.

Table: zones
Columns:
    id              UUID primary key (auto-generated)
    name            Human-readable zone name (e.g., "Andheri West")
    geometry        PostGIS POLYGON — the geographic boundary
    zone_type       Enum: residential, commercial, transit, market, park, hospital
    cluster_id      K-Means cluster assignment (set during ML Phase 3)
    latitude        Centroid latitude (for quick lookups without PostGIS)
    longitude       Centroid longitude
    area_sqm        Zone area in square meters
    population      Estimated population in zone
    is_active       Whether this zone is currently monitored
    created_at      Timestamp of record creation
    updated_at      Timestamp of last update

INDEX STRATEGY
--------------
Indexes for this table are created exclusively by Alembic migration
001_initial_schema.py. They are NOT redeclared in __table_args__ here.

Reason: SQLAlchemy's Index() in __table_args__ causes
    CREATE INDEX ix_zones_cluster_id ON zones (cluster_id)
to be issued by create_all(). If Alembic has already run and created
the same index, PostgreSQL raises:
    DuplicateTableError: relation "ix_zones_cluster_id" already exists

The argument postgresql_if_not_exists=True does NOT exist in SQLAlchemy
2.x and raises:
    ArgumentError: Argument 'postgresql_if_not_exists' is not accepted
    by dialect 'postgresql' on behalf of <class '...Index'>

Solution: Remove standalone Index() objects from __table_args__.
The column-level index=True on `name` is safe because SQLAlchemy tracks
it as part of the column definition and skips it with checkfirst=True.
"""

import uuid
import enum
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    String,
    Float,
    Integer,
    Boolean,
    DateTime,
    Enum as SAEnum,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from geoalchemy2 import Geometry

from app.db.postgres import Base


class ZoneType(str, enum.Enum):
    """
    Valid zone types for the city twin.

    Inherits from both str and enum.Enum so that:
      - ZoneType.RESIDENTIAL == "residential"   (str comparison works)
      - isinstance(ZoneType.RESIDENTIAL, str)   (True — JSON serializable)
      - it is a proper Enum importable as ZoneType from this module
      - SQLAlchemy SAEnum accepts its .value strings directly
    """
    RESIDENTIAL = "residential"
    COMMERCIAL  = "commercial"
    TRANSIT     = "transit"
    MARKET      = "market"
    PARK        = "park"
    HOSPITAL    = "hospital"
    MIXED       = "mixed"


class Zone(Base):
    """
    SQLAlchemy ORM model for the zones table.

    Relationships:
        sensors     → one zone has many sensors
        incidents   → one zone has many incidents
    """

    __tablename__ = "zones"

    # ── Primary Key ──────────────────────────────────────────
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("uuid_generate_v4()"),
        comment="Unique zone identifier",
    )

    # ── Zone Identity ─────────────────────────────────────────
    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
        comment="Human-readable zone name",
    )
    code: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        unique=True,
        comment="Short code e.g. ZONE_01, ANDHERI_W",
    )
    zone_type: Mapped[str] = mapped_column(
        SAEnum(
            "residential",
            "commercial",
            "transit",
            "market",
            "park",
            "hospital",
            "mixed",
            name="zone_type_enum",
            # create_type=False: do NOT issue CREATE TYPE at ORM level.
            # Alembic migration 001 already created this enum type.
            # Issuing it again causes DuplicateObjectError.
            create_type=False,
        ),
        nullable=False,
        default="mixed",
        comment="Zone classification",
    )

    # ── Geography ─────────────────────────────────────────────
    geometry: Mapped[Optional[object]] = mapped_column(
        Geometry(geometry_type="POLYGON", srid=4326),
        nullable=True,
        comment="PostGIS polygon boundary (WGS84)",
    )
    latitude: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Centroid latitude in decimal degrees",
    )
    longitude: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        comment="Centroid longitude in decimal degrees",
    )
    area_sqm: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        comment="Zone area in square meters",
    )

    # ── Demographics ──────────────────────────────────────────
    population: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="Estimated residential population",
    )
    population_density: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
        comment="Population per square kilometer",
    )

    # ── ML Attributes ─────────────────────────────────────────
    cluster_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="K-Means cluster assignment from Phase 3",
    )

    # ── Status ────────────────────────────────────────────────
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        comment="Whether this zone is actively monitored",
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

    # ── Relationships ─────────────────────────────────────────
    sensors: Mapped[list["Sensor"]] = relationship(   # noqa: F821
        "Sensor",
        back_populates="zone",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    incidents: Mapped[list["Incident"]] = relationship(  # noqa: F821
        "Incident",
        back_populates="zone",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    # ── Table Args ────────────────────────────────────────────
    # NOTE: No standalone Index() objects here.
    # All indexes (ix_zones_lat_lon, ix_zones_zone_type, ix_zones_cluster_id)
    # are created by Alembic migration 001_initial_schema.py.
    # Adding them here AND in Alembic causes DuplicateTableError.
    # The only index defined at the column level is `name` (index=True above),
    # which Alembic also creates as ix_zones_name — this is reconciled by
    # Alembic's autogenerate and is safe.
    __table_args__ = ()

    def __repr__(self) -> str:
        return f"<Zone id={self.id} name={self.name!r} type={self.zone_type}>"