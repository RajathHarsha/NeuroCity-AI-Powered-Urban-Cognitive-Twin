"""
MongoDB models package.
Only exports MongoDB document models.
Never imports from app.models.postgres — that causes circular import chains.
"""

from app.models.mongo.sensor_reading import SensorReading
from app.models.mongo.prediction import Prediction
from app.models.mongo.alert import Alert

__all__ = [
    "SensorReading",
    "Prediction",
    "Alert",
]