"""
NeuroCity — API v1 Router Registry
=====================================
Registers all v1 routers into a single APIRouter.
main.py includes this router under the /api/v1 prefix.
"""

from fastapi import APIRouter

from app.api.v1.routers.auth import router as auth_router
from app.api.v1.routers.zones import router as zones_router
from app.api.v1.routers.incidents import router as incidents_router
from app.api.v1.routers.simulations import router as simulations_router
from app.api.v1.routers.alerts import router as alerts_router
from app.api.v1.routers.predictions import router as predictions_router
from app.api.v1.routers.users import router as users_router
from app.api.v1.routers.sensors import router as sensors_router
from app.api.v1.routers.air_quality import router as air_quality_router
from app.api.v1.routers.brain import router as brain_router
from app.api.v1.routers.citizen import router as citizen_router
from app.api.v1.routers.ledger import router as ledger_router
# Master v1 router
api_v1_router = APIRouter(prefix="/api/v1")

# Register all sub-routers
api_v1_router.include_router(auth_router)
api_v1_router.include_router(zones_router)
api_v1_router.include_router(incidents_router)
api_v1_router.include_router(simulations_router)
api_v1_router.include_router(alerts_router)
api_v1_router.include_router(predictions_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(sensors_router)
api_v1_router.include_router(air_quality_router)
api_v1_router.include_router(brain_router)
api_v1_router.include_router(citizen_router)
api_v1_router.include_router(ledger_router)