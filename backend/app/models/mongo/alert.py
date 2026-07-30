"""
NeuroCity — Alert MongoDB Document Model
Fix: Replaced Indexed() type annotations with plain types + Settings.indexes
Fix: Moved all indexes to Settings.indexes using pymongo IndexModel
Fix: Added model_config
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
import uuid as uuid_lib

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


class Alert(Document):
    """
    MongoDB document model for real-time city alerts.
    """

    # Identity
    alert_id: str = Field(
        default_factory=lambda: str(uuid_lib.uuid4()),
    )
    zone_id: Optional[str] = None

    # Classification
    alert_type: str
    severity: str  # low | medium | high | critical

    # Content
    title: str
    message: str
    recommended_actions: List[str] = Field(default_factory=list)

    # Source
    triggered_by: str
    model_name: Optional[str] = None
    ml_confidence: Optional[float] = None

    # Status
    is_acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    is_resolved: bool = False
    resolved_at: Optional[datetime] = None

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Extra Context
    extra_context: Dict[str, Any] = Field(default_factory=dict)

    model_config = {"populate_by_name": True, "protected_namespaces": ()}

    class Settings:
        name = "alerts"
        indexes = [
            IndexModel(
                [("zone_id", ASCENDING), ("created_at", DESCENDING)],
                name="idx_zone_created",
            ),
            IndexModel(
                [("severity", ASCENDING), ("is_acknowledged", ASCENDING)],
                name="idx_severity_ack",
            ),
            IndexModel(
                [("alert_type", ASCENDING), ("created_at", DESCENDING)],
                name="idx_type_created",
            ),
            IndexModel(
                [("is_resolved", ASCENDING)],
                name="idx_resolved",
            ),
            # TTL: delete alerts after 7 days
            IndexModel(
                [("created_at", ASCENDING)],
                name="idx_ttl_7days",
                expireAfterSeconds=604800,
            ),
        ]

    def __repr__(self) -> str:
        return (
            f"<Alert type={self.alert_type} "
            f"severity={self.severity} "
            f"zone={self.zone_id}>"
        )