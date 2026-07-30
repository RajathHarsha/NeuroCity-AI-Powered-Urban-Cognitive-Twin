"""
PostgreSQL models package.
Import all models here so SQLAlchemy Base.metadata knows about them.
This file is imported by db/postgres.py init_db() function.
"""

from app.models.postgres.zone import Zone, ZoneType
from app.models.postgres.sensor import Sensor
from app.models.postgres.incident import Incident
from app.models.postgres.simulation import Simulation
from app.models.postgres.user import User, UserRole

__all__ = [
    "Zone",
    "ZoneType",
    "Sensor",
    "Incident",
    "Simulation",
    "User",
    "UserRole",
]