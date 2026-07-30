from pydantic import BaseModel
from typing import List, Optional

class RunSimulationSchema(BaseModel):
    name: str
    event_type: str
    affected_zones: List[str]
    duration_hours: float = 2.0
    description: Optional[str] = None