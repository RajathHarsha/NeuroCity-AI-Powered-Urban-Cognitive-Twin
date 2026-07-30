"""
NeuroCity — Zones Router
=========================
GET endpoints  → public (optional auth)
POST/PATCH/DELETE → requires planner or admin
"""

from typing import Optional, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.db.postgres import get_db
from app.models.postgres.user import User
from app.models.postgres.zone import Zone
from app.models.postgres.sensor import Sensor
from app.core.dependencies import (
    get_current_user_optional,
    get_current_active_user,
    require_planner,
    require_admin,
)

router = APIRouter(prefix="/zones", tags=["zones"])


# ─────────────────────────────────────────────────────────────
# READ endpoints — public (optional auth)
# ─────────────────────────────────────────────────────────────

@router.get("", summary="List all city zones")
async def list_zones(
    zone_type: Optional[str] = Query(None, description="Filter by zone type"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    Returns all city zones with coordinates.
    Public endpoint — no authentication required.
    """
    query = select(Zone)

    if zone_type:
        query = query.where(Zone.zone_type == zone_type)
    if is_active is not None:
        query = query.where(Zone.is_active == is_active)

    # Count total
    count_result = await db.execute(
        select(func.count()).select_from(query.subquery())
    )
    total = count_result.scalar() or 0

    # Paginate
    offset = (page - 1) * page_size
    query = query.order_by(Zone.code).offset(offset).limit(page_size)
    result = await db.execute(query)
    zones = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "zones": [_zone_to_dict(z) for z in zones],
    }


@router.get("/{zone_id}", summary="Get single zone by ID")
async def get_zone(
    zone_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Get a single zone by UUID or code. Public endpoint."""
    zone = await _get_zone_or_404(zone_id, db)
    return _zone_to_dict(zone)


@router.get("/{zone_id}/sensors", summary="Get sensors in a zone")
async def get_zone_sensors(
    zone_id: str,
    sensor_type: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Get all sensors in a zone. Public endpoint."""
    zone = await _get_zone_or_404(zone_id, db)

    query = select(Sensor).where(Sensor.zone_id == zone.id)
    if sensor_type:
        query = query.where(Sensor.sensor_type == sensor_type)

    result = await db.execute(query)
    sensors = result.scalars().all()

    return {
        "zone_id": str(zone.id),
        "zone_name": zone.name,
        "total": len(sensors),
        "sensors": [_sensor_to_dict(s) for s in sensors],
    }


@router.get("/{zone_id}/metrics", summary="Get live metrics for a zone")
async def get_zone_metrics(
    zone_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """
    Returns current metrics snapshot for a zone.
    Public endpoint — data is non-sensitive city intelligence.
    """
    zone = await _get_zone_or_404(zone_id, db)

    # Get sensor count for this zone
    sensor_result = await db.execute(
        select(func.count()).where(Sensor.zone_id == zone.id)
    )
    sensor_count = sensor_result.scalar() or 0

    return {
        "zone_id": str(zone.id),
        "zone_name": zone.name,
        "zone_type": zone.zone_type,
        "sensor_count": sensor_count,
        "current_flow": None,       # populated by sensor ingestion service
        "current_pm25": None,
        "current_crowd_density": None,
        "active_incidents": 0,
        "last_updated": None,
    }


# ─────────────────────────────────────────────────────────────
# WRITE endpoints — require auth
# ─────────────────────────────────────────────────────────────

@router.post("", status_code=status.HTTP_201_CREATED, summary="Create a new zone")
async def create_zone(
    zone_data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Create a new city zone. Admin only."""
    # Check code uniqueness
    existing = await db.execute(
        select(Zone).where(Zone.code == zone_data.get("code"))
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Zone with code {zone_data.get('code')} already exists",
        )

    zone = Zone(
        name=zone_data["name"],
        code=zone_data["code"],
        zone_type=zone_data.get("zone_type", "mixed"),
        latitude=zone_data["latitude"],
        longitude=zone_data["longitude"],
        area_sqm=zone_data.get("area_sqm"),
        population=zone_data.get("population"),
        is_active=zone_data.get("is_active", True),
    )
    db.add(zone)
    await db.commit()
    await db.refresh(zone)
    return _zone_to_dict(zone)


@router.patch("/{zone_id}", summary="Update a zone")
async def update_zone(
    zone_id: str,
    zone_data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_planner),
):
    """Update zone properties. Planner or Admin only."""
    zone = await _get_zone_or_404(zone_id, db)

    allowed_fields = {
        "name", "zone_type", "latitude", "longitude",
        "area_sqm", "population", "is_active",
    }
    for field, value in zone_data.items():
        if field in allowed_fields:
            setattr(zone, field, value)

    await db.commit()
    await db.refresh(zone)
    return _zone_to_dict(zone)


@router.delete("/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_zone(
    zone_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Delete a zone. Admin only."""
    zone = await _get_zone_or_404(zone_id, db)
    await db.delete(zone)
    await db.commit()


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

async def _get_zone_or_404(zone_id: str, db: AsyncSession) -> Zone:
    """Fetch zone by UUID or code, raise 404 if not found."""
    # Try UUID first
    try:
        UUID(zone_id)
        result = await db.execute(select(Zone).where(Zone.id == zone_id))
    except ValueError:
        # Not a UUID — try by code
        result = await db.execute(select(Zone).where(Zone.code == zone_id))

    zone = result.scalar_one_or_none()
    if not zone:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Zone '{zone_id}' not found",
        )
    return zone


def _zone_to_dict(z: Zone) -> dict:
    return {
        "id": str(z.id),
        "name": z.name,
        "code": z.code,
        "zone_type": z.zone_type,
        "latitude": float(z.latitude),
        "longitude": float(z.longitude),
        "area_sqm": float(z.area_sqm) if z.area_sqm else None,
        "population": z.population,
        "cluster_id": z.cluster_id if hasattr(z, "cluster_id") else None,
        "is_active": z.is_active,
        "created_at": z.created_at.isoformat() if z.created_at else None,
    }


def _sensor_to_dict(s: Sensor) -> dict:
    return {
        "id": str(s.id),
        "zone_id": str(s.zone_id),
        "station_code": s.station_code,
        "sensor_type": s.sensor_type,
        "latitude": float(s.latitude) if s.latitude else None,
        "longitude": float(s.longitude) if s.longitude else None,
        "manufacturer": s.manufacturer,
        "model_number": s.model_number,
        "is_active": s.is_active,
        "last_reading_at": s.last_reading_at.isoformat() if s.last_reading_at else None,
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }