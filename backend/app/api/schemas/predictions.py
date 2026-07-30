from pydantic import BaseModel
from typing import Optional

class PredictSchema(BaseModel):
    zone_id: str
    horizon_minutes: int = 60
    features: Optional[dict] = None