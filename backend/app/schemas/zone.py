"""
NeuroCity — Zone Pydantic Schemas
=====================================
Request and response models for city zones.
"""

import uuid
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class ZoneBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    code: str = Field(..., min_length=1, max_length=20)
    zone_type: str = "mixed"
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    area_sqm: Optional[float] = Field(None, ge=0)
    population: Optional[int] = Field(None, ge=0)


class ZoneCreate(ZoneBase):
    """Schema for creating a new zone."""
    pass


class ZoneUpdate(BaseModel):
    """Schema for updating a zone — all fields optional."""
    name: Optional[str] = None
    zone_type: Optional[str] = None
    is_active: Optional[bool] = None
    cluster_id: Optional[int] = None
    population: Optional[int] = None


class ZoneResponse(BaseModel):
    """Zone data returned in API responses."""
    id: uuid.UUID
    name: str
    code: str
    zone_type: str
    latitude: float
    longitude: float
    area_sqm: Optional[float] = None
    population: Optional[int] = None
    cluster_id: Optional[int] = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ZoneMetrics(BaseModel):
    """
    Real-time metrics for a zone.
    Returned by GET /zones/{id}/metrics.
    """
    zone_id: str
    zone_name: str
    current_flow: Optional[float] = None
    current_pm25: Optional[float] = None
    current_crowd_density: Optional[float] = None
    active_incidents: int = 0
    sensor_count: int = 0
    last_updated: Optional[datetime] = None


class ZoneListResponse(BaseModel):
    """Response for listing all zones."""
    total: int
    zones: List[ZoneResponse]