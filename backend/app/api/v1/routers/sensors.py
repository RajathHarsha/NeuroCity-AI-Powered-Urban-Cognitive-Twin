"""
NeuroCity — Sensors Router
===========================
GET endpoints  → public (optional auth)
POST/PATCH/DELETE → admin only
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.db.postgres import get_db
from app.models.postgres.user import User
from app.models.postgres.sensor import Sensor
from app.core.dependencies import (
    get_current_user_optional,
    require_admin,
)

router = APIRouter(prefix="/sensors", tags=["sensors"])


# ─────────────────────────────────────────────────────────────
# READ endpoints — public
# ─────────────────────────────────────────────────────────────

@router.get("", summary="List all sensors")
async def list_sensors(
    zone_id: Optional[str] = Query(None),
    sensor_type: Optional[str] = Query(None, description="traffic|air_quality|crowd|noise|weather"),
    is_active: Optional[bool] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """List sensors. Public endpoint."""
    query = select(Sensor)

    if zone_id:
        query = query.where(Sensor.zone_id == zone_id)
    if sensor_type:
        query = query.where(Sensor.sensor_type == sensor_type)
    if is_active is not None:
        query = query.where(Sensor.is_active == is_active)

    count_result = await db.execute(
        select(func.count()).select_from(query.subquery())
    )
    total = count_result.scalar() or 0

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(Sensor.station_code).offset(offset).limit(page_size)
    )
    sensors = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "sensors": [_sensor_to_dict(s) for s in sensors],
    }


@router.get("/{sensor_id}", summary="Get single sensor")
async def get_sensor(
    sensor_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Get a sensor by ID or station_code. Public endpoint."""
    sensor = await _get_sensor_or_404(sensor_id, db)
    return _sensor_to_dict(sensor)


# ─────────────────────────────────────────────────────────────
# WRITE endpoints — admin only
# ─────────────────────────────────────────────────────────────

@router.post("", status_code=status.HTTP_201_CREATED)
async def create_sensor(
    sensor_data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Create a sensor. Admin only."""
    sensor = Sensor(
        zone_id=sensor_data["zone_id"],
        station_code=sensor_data["station_code"],
        sensor_type=sensor_data.get("sensor_type", "traffic"),
        latitude=sensor_data.get("latitude"),
        longitude=sensor_data.get("longitude"),
        manufacturer=sensor_data.get("manufacturer"),
        model_number=sensor_data.get("model_number"),
        is_active=sensor_data.get("is_active", True),
    )
    db.add(sensor)
    await db.commit()
    await db.refresh(sensor)
    return _sensor_to_dict(sensor)


@router.patch("/{sensor_id}")
async def update_sensor(
    sensor_id: str,
    update_data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Update sensor. Admin only."""
    sensor = await _get_sensor_or_404(sensor_id, db)
    allowed = {"latitude", "longitude", "is_active", "manufacturer", "model_number"}
    for field, value in update_data.items():
        if field in allowed:
            setattr(sensor, field, value)
    await db.commit()
    await db.refresh(sensor)
    return _sensor_to_dict(sensor)


@router.delete("/{sensor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_sensor(
    sensor_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Delete sensor. Admin only."""
    sensor = await _get_sensor_or_404(sensor_id, db)
    await db.delete(sensor)
    await db.commit()


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

async def _get_sensor_or_404(sensor_id: str, db: AsyncSession) -> Sensor:
    try:
        UUID(sensor_id)
        result = await db.execute(select(Sensor).where(Sensor.id == sensor_id))
    except ValueError:
        result = await db.execute(
            select(Sensor).where(Sensor.station_code == sensor_id)
        )
    sensor = result.scalar_one_or_none()
    if not sensor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sensor '{sensor_id}' not found",
        )
    return sensor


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