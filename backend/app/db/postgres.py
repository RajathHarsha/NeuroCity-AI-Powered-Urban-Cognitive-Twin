"""
NeuroCity Backend — PostgreSQL Connection Manager
==================================================
Sets up the async SQLAlchemy engine and session factory.

Exports:
    engine            — AsyncEngine, used by Alembic and startup
    AsyncSessionLocal — session factory, used in get_db()
    Base              — declarative base for all ORM models
    get_db()          — FastAPI dependency, yields a session per request

ARCHITECTURE NOTE — why init_db() does NOT call create_all()
-------------------------------------------------------------
Alembic is the sole owner of the PostgreSQL schema in this project.
Alembic migration 001_initial_schema.py creates all tables, enums,
indexes, and extensions. If create_all() were also called at startup
it would attempt to re-create objects that already exist, causing:

    asyncpg.exceptions.DuplicateTableError
    asyncpg.exceptions.DuplicateObjectError   (for enum types)
    ProgrammingError: relation "ix_zones_cluster_id" already exists

init_db() therefore only:
  1. Verifies the connection is alive
  2. Creates PostgreSQL extensions with IF NOT EXISTS (idempotent)

Usage in a FastAPI route:
    from app.db.postgres import get_db
    from sqlalchemy.ext.asyncio import AsyncSession

    @router.get("/zones")
    async def list_zones(db: AsyncSession = Depends(get_db)):
        result = await db.execute(select(Zone))
        return result.scalars().all()
"""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    AsyncEngine,
    create_async_engine,
    async_sessionmaker,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text
from loguru import logger

from app.core.config import settings


# ─────────────────────────────────────────────────────────────
# Declarative Base
# All PostgreSQL ORM models inherit from this Base class
# ─────────────────────────────────────────────────────────────
class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy ORM models.
    Provides the metadata registry and declarative mapping.
    """
    pass


# ─────────────────────────────────────────────────────────────
# Async Engine
# ─────────────────────────────────────────────────────────────
engine: AsyncEngine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,       # log all SQL statements in debug mode
    pool_size=10,               # number of persistent connections
    max_overflow=20,            # extra connections allowed above pool_size
    pool_pre_ping=True,         # verify connection health before using
    pool_recycle=3600,          # recycle connections after 1 hour
)


# ─────────────────────────────────────────────────────────────
# Session Factory
# ─────────────────────────────────────────────────────────────
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,    # don't expire objects after commit
    autocommit=False,
    autoflush=False,
)


# ─────────────────────────────────────────────────────────────
# FastAPI Dependency — get_db()
# ─────────────────────────────────────────────────────────────
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that provides a database session per request.

    Usage in routes:
        async def my_route(db: AsyncSession = Depends(get_db)):
            ...

    The session is automatically committed on success,
    rolled back on exception, and closed after the request.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception as exc:
            await session.rollback()
            logger.error(f"Database session error: {exc}")
            raise
        finally:
            await session.close()


# ─────────────────────────────────────────────────────────────
# Database Health Check
# ─────────────────────────────────────────────────────────────
async def check_postgres_health() -> dict:
    """
    Verify that PostgreSQL is reachable and PostGIS is installed.
    Called at application startup and by the /health endpoint.

    Returns:
        dict with status, postgres_version, and postgis_version
    """
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(text("SELECT version()"))
            pg_version = result.scalar()

            try:
                postgis_result = await session.execute(
                    text("SELECT PostGIS_version()")
                )
                postgis_version = postgis_result.scalar()
            except Exception:
                postgis_version = "PostGIS not available"

            logger.success(f"PostgreSQL connected: {pg_version[:60]}...")
            logger.success(f"PostGIS version: {postgis_version}")

            return {
                "status": "healthy",
                "postgres_version": pg_version,
                "postgis_version": postgis_version,
            }
    except Exception as exc:
        logger.error(f"PostgreSQL health check failed: {exc}")
        return {
            "status": "unhealthy",
            "error": str(exc),
        }


# ─────────────────────────────────────────────────────────────
# Database Initialization
# ─────────────────────────────────────────────────────────────
async def init_db() -> None:
    """
    Verify database connectivity and ensure PostgreSQL extensions exist.

    CRITICAL: This function does NOT call Base.metadata.create_all().

    Table creation is managed exclusively by Alembic migrations.
    Run `alembic upgrade head` before starting the application.

    This function only creates extensions with IF NOT EXISTS — which
    is safe to run on every startup because the clause is idempotent.
    """
    async with engine.begin() as conn:
        # IF NOT EXISTS makes these safe to run on every startup.
        # They are no-ops when the extensions already exist.
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        await conn.execute(text('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"'))
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))

    logger.success("PostgreSQL extensions verified (postgis, uuid-ossp, pg_trgm)")


# ─────────────────────────────────────────────────────────────
# Drop All Tables — TEST USE ONLY
# ─────────────────────────────────────────────────────────────
async def drop_db() -> None:
    """
    Drop all tables. Used in testing only.
    NEVER call this in production.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    logger.warning("All database tables dropped")