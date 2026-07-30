"""
NeuroCity — Alert Pydantic Schemas
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel


class AlertCreate(BaseModel):
    """Request body for creating a manual alert."""
    zone_id: Optional[str] = None
    alert_type: str
    severity: str
    title: str
    message: str
    recommended_actions: List[str] = []
    triggered_by: str = "human"


class AlertAcknowledge(BaseModel):
    """Request body for acknowledging an alert."""
    acknowledged_by: str


class AlertResponse(BaseModel):
    """Alert data in API responses."""
    alert_id: str
    zone_id: Optional[str] = None
    alert_type: str
    severity: str
    title: str
    message: str
    recommended_actions: List[str]
    triggered_by: str
    is_acknowledged: bool
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    is_resolved: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertListResponse(BaseModel):
    total: int
    alerts: List[AlertResponse]


class WebSocketMessage(BaseModel):
    """Message structure sent over WebSocket connections."""
    event: str          # alert_created | prediction_ready | incident_detected
    payload: Dict[str, Any]
    timestamp: datetime