from pydantic import BaseModel
from typing import Optional

class CreateIncidentSchema(BaseModel):
    zone_id: Optional[str] = None
    incident_type: str
    severity: int  # 1-5
    description: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class UpdateIncidentSchema(BaseModel):
    status: Optional[str] = None
    operator_notes: Optional[str] = None
    resolved_at: Optional[str] = None