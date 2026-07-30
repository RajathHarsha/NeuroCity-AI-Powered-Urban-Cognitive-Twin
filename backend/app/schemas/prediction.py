"""
NeuroCity — Prediction Pydantic Schemas
Schemas for ML model prediction requests and responses.
"""

from typing import Optional, Dict, List, Any
from pydantic import BaseModel, Field


class PredictionRequest(BaseModel):
    """
    Request body for POST /predictions/traffic.
    Send current sensor features to get a traffic prediction.
    """
    zone_id: str
    features: Dict[str, float] = Field(
        default_factory=dict,
        description="Feature dict matching the trained model's feature columns. "
                    "Missing features default to 0.0.",
    )
    horizon_minutes: int = Field(
        60,
        ge=5,
        le=1440,
        description="How many minutes ahead to predict (5–1440)",
    )


class PredictionResponse(BaseModel):
    """Response from the ML prediction endpoint."""
    zone_id: str
    predicted_flow: float
    unit: str = "vehicles/hour"
    horizon_minutes: int
    model_used: str
    confidence: str
    feature_count: int


class BatchPredictionRequest(BaseModel):
    """Request body for predicting multiple zones at once."""
    zone_ids: List[str]
    features: Dict[str, float] = Field(default_factory=dict)
    horizon_minutes: int = Field(60, ge=5, le=1440)


class BatchPredictionResponse(BaseModel):
    """Response for batch predictions."""
    predictions: List[PredictionResponse]
    total_zones: int
    model_used: str


class ModelInfoResponse(BaseModel):
    """Information about the currently loaded ML model."""
    model_name: str
    is_ready: bool
    feature_count: int
    feature_columns: List[str]
    test_mae: Optional[float] = None
    test_r2: Optional[float] = None