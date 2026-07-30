"""
NeuroCity — Sensor Pydantic Schemas
"""

import uuid
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class SensorBase(BaseModel):
    station_code: str = Field(..., min_length=1, max_length=50)
    sensor_type: str
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    manufacturer: Optional[str] = None
    model_number: Optional[str] = None


class SensorCreate(SensorBase):
    zone_id: uuid.UUID


class SensorResponse(BaseModel):
    id: uuid.UUID
    zone_id: uuid.UUID
    station_code: str
    sensor_type: str
    latitude: float
    longitude: float
    manufacturer: Optional[str] = None
    model_number: Optional[str] = None
    is_active: bool
    last_reading_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SensorListResponse(BaseModel):
    total: int
    sensors: List[SensorResponse]