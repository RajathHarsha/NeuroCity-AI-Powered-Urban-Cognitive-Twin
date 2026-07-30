"""
NeuroCity Backend — FastAPI Application Entry Point
====================================================
Phase 4 update: Adds all API routers.
Phase 5 update: Adds WebSocket router and background broadcasters.
Phase 6 update: Adds rate limiting, request logging, and global exception handling.

Startup sequence:
    1. Connect PostgreSQL
    2. Connect MongoDB
    3. Connect Redis
    4. Register all API routes
    5. Start accepting HTTP + WebSocket requests
    6. Launch background broadcasters
"""

import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

# ── Rate limiting imports ─────────────────────────────────────────────────────
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# ── App imports ───────────────────────────────────────────────────────────────
from app.core.config import settings
from app.core.logging import RequestLoggingMiddleware
from app.db.postgres import init_db, check_postgres_health
from app.db.mongo import init_mongodb, close_mongodb, check_mongo_health
from app.db.redis import init_redis, close_redis, check_redis_health

# ── WebSocket router import ──────────────────────────────────────────────────
from app.routers import ws as ws_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """Startup and shutdown lifecycle."""
    logger.info("=" * 55)
    logger.info(f"Starting {settings.APP_NAME} Backend")
    logger.info(f"Environment: {settings.APP_ENV}")
    logger.info("=" * 55)

    # PostgreSQL — critical
    logger.info("Initializing PostgreSQL...")
    try:
        await init_db()
        pg_health = await check_postgres_health()
        if pg_health["status"] == "healthy":
            logger.success("PostgreSQL: OK")
        else:
            logger.error(f"PostgreSQL unhealthy: {pg_health.get('error')}")
    except Exception as e:
        logger.error(f"PostgreSQL initialization failed: {e}")
        raise

    # MongoDB — optional
    logger.info("Initializing MongoDB...")
    try:
        await init_mongodb()
        mongo_health = await check_mongo_health()
        if mongo_health["status"] == "healthy":
            logger.success("MongoDB: OK")
        else:
            logger.warning(f"MongoDB unhealthy: {mongo_health.get('error')}")
    except Exception as e:
        logger.error(
            f"MongoDB initialization failed: {e} — "
            "Alert features will be unavailable."
        )

    # Redis — optional
    logger.info("Initializing Redis...")
    try:
        await init_redis()
        redis_health = await check_redis_health()
        if redis_health["status"] == "healthy":
            logger.success("Redis: OK")
        else:
            logger.warning(f"Redis unhealthy: {redis_health.get('error')}")
    except Exception as e:
        logger.error(
            f"Redis initialization failed: {e} — "
            "Caching features will be unavailable."
        )

    logger.info("=" * 55)
    logger.success(f"{settings.APP_NAME} Backend startup complete")
    logger.info(f"API docs:  http://localhost:8000/docs")
    logger.info(f"ReDoc:     http://localhost:8000/redoc")
    logger.info(f"Health:    http://localhost:8000/health")
    logger.info("=" * 55)

    yield

    # Shutdown
    logger.info("Shutting down...")
    try:
        await close_mongodb()
    except Exception:
        pass
    try:
        await close_redis()
    except Exception:
        pass
    logger.info("Shutdown complete.")


# ── Create FastAPI app ────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "NeuroCity Urban Cognitive Twin — REST API\n\n"
        "Real-time city intelligence: traffic prediction, "
        "pollution monitoring, crowd analytics, and scenario simulation.\n\n"
        "**Authentication:** Use POST /api/v1/auth/login to get a Bearer token, "
        "then click 'Authorize' above."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# ── Rate limiter ──────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"])
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ── Logging middleware ────────────────────────────────────────────────────────
# NOTE: RequestLoggingMiddleware now skips WebSocket connections internally
app.add_middleware(RequestLoggingMiddleware)

# ── CORS Middleware ───────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Global exception handler ──────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", str(uuid.uuid4())[:8])
    logger.error(f"Unhandled exception: {exc} | request_id={request_id}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc),
            "request_id": request_id,
        },
    )

# ── Include API Routes ────────────────────────────────────────────────────────
from app.api.v1.router import api_v1_router  # noqa: E402
app.include_router(api_v1_router)

# NOTE: sensors and traffic routers are already included in api_v1_router
# If you created them separately, register them in api_v1/router.py instead

# ── Include WebSocket Router ──────────────────────────────────────────────────
app.include_router(ws_router.router)

# ── System Endpoints ──────────────────────────────────────────────────────────
@app.get("/health", tags=["System"], summary="Health check for all services")
async def health_check() -> JSONResponse:
    """
    Check health of all connected services.
    Returns HTTP 200 if all healthy, HTTP 503 if any service is down.
    """
    pg_health = await check_postgres_health()

    try:
        mongo_health = await check_mongo_health()
    except Exception as e:
        mongo_health = {"status": "unhealthy", "error": str(e)}

    try:
        redis_health = await check_redis_health()
    except Exception as e:
        redis_health = {"status": "unhealthy", "error": str(e)}

    all_healthy = all([
        pg_health.get("status") == "healthy",
        mongo_health.get("status") == "healthy",
        redis_health.get("status") == "healthy",
    ])

    return JSONResponse(
        status_code=200 if all_healthy else 503,
        content={
            "status": "healthy" if all_healthy else "degraded",
            "app": settings.APP_NAME,
            "version": "1.0.0",
            "environment": settings.APP_ENV,
            "services": {
                "postgresql": pg_health,
                "mongodb": mongo_health,
                "redis": redis_health,
            },
        },
    )


@app.get("/", tags=["System"], summary="Root endpoint")
async def root() -> dict:
    return {
        "message": f"Welcome to {settings.APP_NAME} API",
        "docs": "/docs",
        "health": "/health",
        "version": "1.0.0",
        "api_prefix": "/api/v1",
    }


# ── Startup Event: Launch Background Broadcasters ───────────────────────────
@app.on_event("startup")
async def start_background_tasks():
    import asyncio
    asyncio.create_task(ws_router.city_pulse_broadcaster())
    asyncio.create_task(ws_router.sensor_broadcaster())

    # City Brain — fuse CityState every 60s
    from app.brain.engine import run_engine_loop
    asyncio.create_task(run_engine_loop())