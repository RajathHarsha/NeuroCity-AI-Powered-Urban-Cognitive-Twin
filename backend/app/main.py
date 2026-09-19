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
from slowapi.middleware import SlowAPIMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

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

    # ── Background tasks ──────────────────────────────────────────────
    # These were previously started from a separate @app.on_event("startup")
    # hook, which is deprecated when a lifespan is in use and split the
    # lifecycle across two mechanisms. References are retained: a bare
    # asyncio.create_task() result is only weakly referenced by the loop and
    # can be garbage-collected mid-flight.
    import asyncio

    from app.brain.engine import run_engine_loop

    app.state.background_tasks = [
        asyncio.create_task(ws_router.city_pulse_broadcaster(), name="ws-pulse"),
        asyncio.create_task(ws_router.sensor_broadcaster(), name="ws-sensors"),
        asyncio.create_task(run_engine_loop(), name="city-brain"),
    ]

    yield

    # Shutdown
    logger.info("Shutting down...")
    for task in getattr(app.state, "background_tasks", []):
        task.cancel()
    if getattr(app.state, "background_tasks", None):
        await asyncio.gather(*app.state.background_tasks, return_exceptions=True)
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
    # The full internal API surface is only published outside production.
    docs_url="/docs" if settings.DOCS_ENABLED else None,
    redoc_url="/redoc" if settings.DOCS_ENABLED else None,
    openapi_url="/openapi.json" if settings.DOCS_ENABLED else None,
    lifespan=lifespan,
)

# ── Rate limiter ──────────────────────────────────────────────────────────────
# NOTE: registering the Limiter and its exception handler is NOT enough.
# slowapi only enforces `default_limits` when SlowAPIMiddleware is installed;
# without it, limits apply solely to routes carrying an explicit
# @limiter.limit decorator. The previous revision had neither the middleware
# nor a single decorator, so despite the "Phase 6: Adds rate limiting" note in
# the module docstring, /auth/login was completely unthrottled.
limiter = Limiter(key_func=get_remote_address, default_limits=["100/minute"])
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)


# ── Security headers ─────────────────────────────────────────────────────────
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Baseline hardening headers. The API serves JSON, so a restrictive CSP is
    safe here; the Next.js frontend sets its own policy.
    """

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        if not settings.DOCS_ENABLED:
            # Swagger UI needs inline scripts and a CDN, so only lock the CSP
            # down where the docs are not being served.
            response.headers.setdefault(
                "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
            )
        if settings.APP_ENV == "production":
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response


app.add_middleware(SecurityHeadersMiddleware)

# ── Logging middleware ────────────────────────────────────────────────────────
# NOTE: RequestLoggingMiddleware now skips WebSocket connections internally
app.add_middleware(RequestLoggingMiddleware)

# ── CORS Middleware ───────────────────────────────────────────────────────────
# allow_credentials=True must not be paired with wildcard methods/headers:
# it widens what a malicious origin can do if the origin list is ever
# misconfigured. Both lists are now explicit.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    max_age=600,
)

# ── Global exception handler ──────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", str(uuid.uuid4())[:8])
    # Log the full exception server-side...
    logger.opt(exception=exc).error(
        f"Unhandled exception | request_id={request_id} | path={request.url.path}"
    )
    # ...but never return str(exc) to the client. It leaked SQL fragments,
    # absolute filesystem paths and connection strings.
    body = {
        "error": "Internal server error",
        "request_id": request_id,
    }
    if settings.DEBUG and settings.APP_ENV != "production":
        body["detail"] = str(exc)
    return JSONResponse(status_code=500, content=body)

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

    # Only PostgreSQL is load-bearing. The lifespan explicitly treats Mongo
    # and Redis as optional and continues without them, so returning 503 when
    # one is down contradicts the service own degradation model and causes an
    # orchestrator liveness probe to kill a pod that is still serving traffic.
    #
    # 503 is therefore reserved for PostgreSQL. Everything else reports
    # "degraded" with a 200 so operators can see it without a restart loop.
    critical_ok = pg_health.get("status") == "healthy"
    all_healthy = critical_ok and all([
        mongo_health.get("status") == "healthy",
        redis_health.get("status") == "healthy",
    ])

    return JSONResponse(
        status_code=200 if critical_ok else 503,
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


@app.get("/health/live", tags=["System"], summary="Liveness probe")
async def liveness() -> dict:
    """Process is up. Deliberately does not touch any dependency."""
    return {"status": "alive"}


@app.get("/health/ready", tags=["System"], summary="Readiness probe")
async def readiness() -> JSONResponse:
    """Ready to serve: requires only the critical dependency (PostgreSQL)."""
    pg = await check_postgres_health()
    ok = pg.get("status") == "healthy"
    return JSONResponse(
        status_code=200 if ok else 503,
        content={"status": "ready" if ok else "not_ready", "postgresql": pg},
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


# Background tasks are launched from the lifespan above, not from a
# deprecated @app.on_event("startup") hook.