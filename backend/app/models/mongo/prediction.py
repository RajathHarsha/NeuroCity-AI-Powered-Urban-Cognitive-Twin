"""
NeuroCity — ML Prediction MongoDB Document Model
Fix: model_name and model_version conflict with Pydantic v2 protected namespace
Fix: Added model_config with protected_namespaces = () to suppress conflict
Fix: Replaced Indexed() type annotations with plain types + Settings.indexes
Fix: Moved all indexes to Settings.indexes using pymongo IndexModel
"""

from datetime import datetime
from typing import Optional, Dict, List
import uuid as uuid_lib

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


class Prediction(Document):
    """
    MongoDB document model for ML model predictions.
    """

    # Identity
    prediction_id: str = Field(
        default_factory=lambda: str(uuid_lib.uuid4()),
    )
    zone_id: str
    sensor_id: Optional[str] = None

    # Model Info
    # Note: field names prefixed with model_ require protected_namespaces=()
    model_name: str
    model_version: str
    prediction_type: str  # traffic | pollution | crowd | incident

    # Time
    horizon_minutes: int
    predicted_at: datetime
    target_datetime: datetime

    # Predictions
    predicted_value: float
    confidence_lower: Optional[float] = None
    confidence_upper: Optional[float] = None
    class_probabilities: Optional[Dict[str, float]] = None

    # Explainability
    shap_values: Optional[Dict[str, float]] = Field(default=None)
    top_features: Optional[List[str]] = Field(default=None)

    # Ground Truth
    actual_value: Optional[float] = Field(default=None)
    absolute_error: Optional[float] = Field(default=None)
    percentage_error: Optional[float] = Field(default=None)

    # Extra Metadata
    extra_metadata: Dict = Field(default_factory=dict)

    # Fix: suppress Pydantic v2 protected namespace warning for model_name, model_version
    model_config = {"populate_by_name": True, "protected_namespaces": ()}

    class Settings:
        name = "predictions"
        indexes = [
            IndexModel(
                [
                    ("zone_id", ASCENDING),
                    ("prediction_type", ASCENDING),
                    ("target_datetime", DESCENDING),
                ],
                name="idx_zone_type_target",
            ),
            IndexModel(
                [("model_name", ASCENDING), ("predicted_at", DESCENDING)],
                name="idx_model_predicted",
            ),
            IndexModel(
                [("prediction_type", ASCENDING), ("target_datetime", DESCENDING)],
                name="idx_type_target",
            ),
            # TTL: delete predictions older than 30 days
            IndexModel(
                [("predicted_at", ASCENDING)],
                name="idx_ttl_30days",
                expireAfterSeconds=2592000,
            ),
        ]

    def set_actual(self, actual: float) -> None:
        self.actual_value = actual
        self.absolute_error = abs(self.predicted_value - actual)
        if actual != 0:
            self.percentage_error = (self.absolute_error / abs(actual)) * 100
        else:
            self.percentage_error = None

    def __repr__(self) -> str:
        return (
            f"<Prediction zone={self.zone_id} "
            f"type={self.prediction_type} "
            f"horizon={self.horizon_minutes}min "
            f"value={self.predicted_value:.2f}>"
        )