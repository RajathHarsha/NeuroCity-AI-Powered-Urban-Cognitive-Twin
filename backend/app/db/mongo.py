"""
NeuroCity Backend — MongoDB Connection Manager
===============================================
Compatible with:
    motor==3.3.2
    pymongo==4.6.3
    beanie==1.23.6

Fixes applied:
    - Supports both authenticated and unauthenticated MongoDB
    - Uses MONGO_URL from .env if set, otherwise builds from components
    - Handles empty credentials gracefully (no-auth mode for local dev)
    - Catches init errors gracefully so app starts even if MongoDB fails
    - Does not import from app.models.postgres (no circular imports)
    - Does not import from app.db.__init__ (no circular imports)
"""

from typing import Optional

import motor.motor_asyncio
from beanie import init_beanie
from loguru import logger

from app.core.config import settings

# Import Mongo document models directly — never via __init__.py
from app.models.mongo.sensor_reading import SensorReading
from app.models.mongo.prediction import Prediction
from app.models.mongo.alert import Alert

# Module-level client and db references
_mongo_client: Optional[motor.motor_asyncio.AsyncIOMotorClient] = None
_mongo_db = None


def _build_mongo_url() -> str:
    """
    Build the MongoDB connection URL based on settings.

    Priority:
    1. Use MONGO_URL from .env/config if explicitly set and non-empty
    2. If MONGO_USER and MONGO_PASSWORD are empty → use no-auth URL
    3. If credentials exist → build authenticated URL with authSource=admin
    """
    # If MONGO_URL is explicitly set and non-empty, use it directly
    if hasattr(settings, 'MONGO_URL') and settings.MONGO_URL:
        logger.debug("MongoDB: using MONGO_URL from settings")
        return settings.MONGO_URL

    # Check if credentials are provided
    user = (settings.MONGO_USER or "").strip()
    password = (settings.MONGO_PASSWORD or "").strip()
    host = settings.MONGO_HOST
    port = settings.MONGO_PORT
    db = settings.MONGO_DB

    if user and password and user.lower() not in ("none", "", "null"):
        # Authenticated connection (Docker/production)
        url = (
            f"mongodb://{user}:{password}"
            f"@{host}:{port}/{db}"
            f"?authSource=admin"
        )
        logger.debug(f"MongoDB: using authenticated connection as '{user}'")
    else:
        # Unauthenticated connection (local development)
        url = f"mongodb://{host}:{port}/{db}"
        logger.debug("MongoDB: using unauthenticated connection (local dev)")

    return url


async def init_mongodb() -> None:
    """
    Initialize the MongoDB async client and register all Beanie document models.

    Called once during FastAPI application startup (lifespan).
    Creates indexes defined in each document model's Settings.indexes.
    """
    global _mongo_client, _mongo_db

    mongo_url = _build_mongo_url()

    logger.info(
        f"Connecting to MongoDB: {settings.MONGO_HOST}:{settings.MONGO_PORT}"
        f" / DB: {settings.MONGO_DB}"
    )

    try:
        _mongo_client = motor.motor_asyncio.AsyncIOMotorClient(
            mongo_url,
            serverSelectionTimeoutMS=5000,   # give up after 5s if can't reach server
            connectTimeoutMS=5000,
            socketTimeoutMS=10000,
            maxPoolSize=10,
            minPoolSize=1,
        )

        # Test connection immediately with ping
        await _mongo_client.admin.command("ping")

        _mongo_db = _mongo_client[settings.MONGO_DB]

        # init_beanie registers the document models with the database
        await init_beanie(
            database=_mongo_db,
            document_models=[
                SensorReading,
                Prediction,
                Alert,
            ],
        )

        logger.success(
            f"MongoDB connected — Database: '{settings.MONGO_DB}' — "
            f"Models: SensorReading, Prediction, Alert"
        )

    except Exception as exc:
        logger.error(f"MongoDB initialization failed: {exc}")
        logger.warning("Alert features will be unavailable. "
                       "Set MONGO_USER/MONGO_PASSWORD in .env if using auth.")
        # Don't re-raise — let app start without MongoDB


async def close_mongodb() -> None:
    """
    Close the MongoDB connection pool.
    Called during FastAPI application shutdown (lifespan).
    """
    global _mongo_client
    if _mongo_client is not None:
        _mongo_client.close()
        _mongo_client = None
        logger.info("MongoDB connection closed")


async def check_mongo_health() -> dict:
    """
    Verify MongoDB connectivity.
    Called during startup and by the /health endpoint.

    Returns a dict with status 'healthy' or 'unhealthy'.
    """
    global _mongo_client

    if _mongo_client is None:
        return {"status": "unhealthy", "error": "MongoDB client not initialized"}

    try:
        # ping the deployment — works with and without auth
        result = await _mongo_client.admin.command("ping")

        # get server version info
        server_info = await _mongo_client.server_info()

        version = server_info.get("version", "unknown")
        logger.success(f"MongoDB healthy — version: {version}")

        return {
            "status": "healthy",
            "mongodb_version": version,
            "ping_ok": result.get("ok") == 1,
        }

    except Exception as exc:
        logger.error(f"MongoDB health check failed: {exc}")
        return {
            "status": "unhealthy",
            "error": str(exc),
        }


def get_mongo_db():
    """Return the current Motor database instance."""
    return _mongo_db


def get_mongo_client() -> Optional[motor.motor_asyncio.AsyncIOMotorClient]:
    """Return the current Motor client instance."""
    return _mongo_client