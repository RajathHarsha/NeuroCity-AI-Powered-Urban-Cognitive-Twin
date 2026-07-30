"""
NeuroCity — Simulation Pydantic Schemas
"""

import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class SimulationCreate(BaseModel):
    """
    Request body for creating a new simulation.
    scenario_json defines what the simulation tests.
    """
    name: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    scenario_json: Optional[Dict[str, Any]] = None


class SimulationResponse(BaseModel):
    id: uuid.UUID
    created_by: Optional[uuid.UUID] = None
    name: str
    description: Optional[str] = None
    scenario_json: Optional[Dict[str, Any]] = None
    result_json: Optional[Dict[str, Any]] = None
    llm_narrative: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    duration_sec: Optional[int] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class SimulationListResponse(BaseModel):
    total: int
    simulations: List[SimulationResponse]