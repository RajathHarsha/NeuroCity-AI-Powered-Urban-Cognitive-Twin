"""
NeuroCity — Database package

Exports all database connection managers.

NOTE: alembic/env.py does NOT import from this file.
It imports directly from app/db/postgres.py via importlib.
This file is used only by FastAPI's main.py at runtime.
"""

# PostgreSQL — always import, this is critical
from app.db.postgres import (
    Base,
    engine,
    AsyncSessionLocal,
    get_db,
    init_db,
    drop_db,
    check_postgres_health,
)

# MongoDB — import separately; failures here must not break Alembic or postgres
try:
    from app.db.mongo import (
        init_mongodb,
        close_mongodb,
        check_mongo_health,
        get_mongo_db,
        get_mongo_client,
    )
except ImportError as _mongo_import_error:
    import warnings
    warnings.warn(
        f"MongoDB (motor/beanie) could not be imported: {_mongo_import_error}. "
        "MongoDB features will be unavailable.",
        ImportWarning,
        stacklevel=2,
    )
    # Provide no-op stubs so other modules that import these names don't crash
    async def init_mongodb(): pass
    async def close_mongodb(): pass
    async def check_mongo_health(): return {"status": "unavailable"}
    def get_mongo_db(): return None
    def get_mongo_client(): return None

# Redis — import separately; failures here must not break Alembic or postgres
try:
    from app.db.redis import (
        init_redis,
        close_redis,
        get_redis,
        check_redis_health,
        cache_set,
        cache_get,
        cache_delete,
        publish_alert,
        CacheKeys,
    )
except ImportError as _redis_import_error:
    import warnings
    warnings.warn(
        f"Redis could not be imported: {_redis_import_error}. "
        "Redis features will be unavailable.",
        ImportWarning,
        stacklevel=2,
    )
    async def init_redis(): pass
    async def close_redis(): pass
    def get_redis(): return None
    async def check_redis_health(): return {"status": "unavailable"}
    async def cache_set(k, v, ttl=60): pass
    async def cache_get(k): return None
    async def cache_delete(k): pass
    async def publish_alert(d): pass
    class CacheKeys: pass


__all__ = [
    # PostgreSQL
    "Base",
    "engine",
    "AsyncSessionLocal",
    "get_db",
    "init_db",
    "drop_db",
    "check_postgres_health",
    # MongoDB
    "init_mongodb",
    "close_mongodb",
    "check_mongo_health",
    "get_mongo_db",
    "get_mongo_client",
    # Redis
    "init_redis",
    "close_redis",
    "get_redis",
    "check_redis_health",
    "cache_set",
    "cache_get",
    "cache_delete",
    "publish_alert",
    "CacheKeys",
]