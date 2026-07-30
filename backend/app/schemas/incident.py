"""
NeuroCity — Incident Pydantic Schemas
"""

import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class IncidentCreate(BaseModel):
    zone_id: Optional[uuid.UUID] = None
    incident_type: str
    severity: int = Field(1, ge=1, le=5)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    description: Optional[str] = None
    ml_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    shap_values: Optional[Dict[str, Any]] = None


class IncidentUpdate(BaseModel):
    status: Optional[str] = None
    severity: Optional[int] = Field(None, ge=1, le=5)
    operator_notes: Optional[str] = None
    description: Optional[str] = None


class IncidentResponse(BaseModel):
    id: uuid.UUID
    zone_id: Optional[uuid.UUID] = None
    incident_type: str
    severity: int
    status: str
    predicted_at: datetime
    confirmed_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    ml_confidence: Optional[float] = None
    shap_values: Optional[Dict[str, Any]] = None
    description: Optional[str] = None
    operator_notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class IncidentListResponse(BaseModel):
    total: int
    incidents: List[IncidentResponse]