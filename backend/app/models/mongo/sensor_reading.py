"""
NeuroCity — Sensor Reading MongoDB Document Model
Fix: Replaced Indexed(str) type annotations with plain types (Beanie v2 compatible)
Fix: Moved all index definitions to Settings.indexes using pymongo IndexModel
Fix: Added model_config to suppress Pydantic v2 namespace warnings
"""

from datetime import datetime
from typing import Optional, Dict, Any

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


class SensorReading(Document):
    """
    MongoDB document model for a single sensor reading.
    """

    # Core Identity
    sensor_id: str
    zone_id: str
    sensor_type: str  # traffic | air_quality | crowd | noise | weather

    # Time
    timestamp: datetime

    # Measurements — flexible dict for different sensor types
    readings: Dict[str, Any] = Field(default_factory=dict)

    # Anomaly Detection
    anomaly_score: Optional[float] = Field(default=None)
    is_anomaly: bool = Field(default=False)

    # Quality Metadata
    data_quality: str = Field(default="good")  # good | degraded | suspect
    source: str = Field(default="iot_sensor")

    model_config = {"populate_by_name": True, "protected_namespaces": ()}

    class Settings:
        name = "sensor_readings"
        indexes = [
            IndexModel(
                [("sensor_id", ASCENDING), ("timestamp", DESCENDING)],
                name="idx_sensor_timestamp",
            ),
            IndexModel(
                [("zone_id", ASCENDING), ("timestamp", DESCENDING)],
                name="idx_zone_timestamp",
            ),
            IndexModel(
                [("sensor_type", ASCENDING), ("timestamp", DESCENDING)],
                name="idx_type_timestamp",
            ),
            IndexModel(
                [("is_anomaly", ASCENDING)],
                name="idx_anomaly",
            ),
            # TTL index: delete documents older than 90 days
            IndexModel(
                [("timestamp", ASCENDING)],
                name="idx_ttl_90days",
                expireAfterSeconds=7776000,
            ),
        ]

    def __repr__(self) -> str:
        return (
            f"<SensorReading sensor={self.sensor_id} "
            f"type={self.sensor_type} "
            f"ts={self.timestamp}>"
        )

    @classmethod
    def create_traffic_reading(
        cls,
        sensor_id: str,
        zone_id: str,
        timestamp: datetime,
        flow: float,
        speed: float,
        occupancy: float,
        anomaly_score: Optional[float] = None,
    ) -> "SensorReading":
        return cls(
            sensor_id=sensor_id,
            zone_id=zone_id,
            sensor_type="traffic",
            timestamp=timestamp,
            readings={
                "flow": round(flow, 2),
                "speed": round(speed, 2),
                "occupancy": round(occupancy, 4),
            },
            anomaly_score=anomaly_score,
            is_anomaly=(anomaly_score is not None and anomaly_score > 0.5),
        )

    @classmethod
    def create_air_quality_reading(
        cls,
        sensor_id: str,
        zone_id: str,
        timestamp: datetime,
        pm25: float,
        pm10: float,
        aqi: int,
        no2: Optional[float] = None,
        anomaly_score: Optional[float] = None,
    ) -> "SensorReading":
        readings: Dict[str, Any] = {
            "pm25": round(pm25, 2),
            "pm10": round(pm10, 2),
            "aqi": aqi,
        }
        if no2 is not None:
            readings["no2"] = round(no2, 2)

        return cls(
            sensor_id=sensor_id,
            zone_id=zone_id,
            sensor_type="air_quality",
            timestamp=timestamp,
            readings=readings,
            anomaly_score=anomaly_score,
            is_anomaly=(anomaly_score is not None and anomaly_score > 0.5),
        )