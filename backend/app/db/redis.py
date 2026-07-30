"""
NeuroCity Backend — Redis Connection Manager
Fix: Use redis.asyncio instead of aioredis (aioredis is deprecated/merged into redis-py)
Fix: Correct async Redis client initialization for redis-py 5.x
"""

from typing import Optional, Any
import json

import redis.asyncio as aioredis
from loguru import logger

from app.core.config import settings

_redis_client: Optional[aioredis.Redis] = None


async def init_redis() -> None:
    """Initialize Redis connection pool."""
    global _redis_client

    logger.info(f"Connecting to Redis: {settings.REDIS_HOST}:{settings.REDIS_PORT}")

    _redis_client = aioredis.from_url(
        settings.REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
        max_connections=20,
        socket_connect_timeout=5,
        socket_timeout=5,
        retry_on_timeout=True,
    )

    # Verify connection
    await _redis_client.ping()
    logger.success(f"Redis connected: {settings.REDIS_HOST}:{settings.REDIS_PORT}")


async def close_redis() -> None:
    """Close Redis connection."""
    global _redis_client
    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None
        logger.info("Redis connection closed")


def get_redis() -> aioredis.Redis:
    """Return the Redis client instance."""
    if _redis_client is None:
        raise RuntimeError(
            "Redis client not initialized. Call init_redis() at application startup."
        )
    return _redis_client


async def check_redis_health() -> dict:
    """Verify Redis is reachable and responsive."""
    try:
        client = get_redis()
        pong = await client.ping()
        info = await client.info("server")

        logger.success(
            f"Redis healthy. Version: {info.get('redis_version', 'unknown')}"
        )

        return {
            "status": "healthy",
            "redis_version": info.get("redis_version", "unknown"),
            "connected_clients": info.get("connected_clients", 0),
            "used_memory_human": info.get("used_memory_human", "unknown"),
            "ping": pong,
        }
    except Exception as exc:
        logger.error(f"Redis health check failed: {exc}")
        return {
            "status": "unhealthy",
            "error": str(exc),
        }


class CacheKeys:
    @staticmethod
    def api_cache(endpoint: str, params_hash: str) -> str:
        return f"cache:api:{endpoint}:{params_hash}"

    @staticmethod
    def jwt_blacklist(jti: str) -> str:
        return f"blacklist:jwt:{jti}"

    @staticmethod
    def rate_limit(user_id: str, window: str) -> str:
        return f"ratelimit:{user_id}:{window}"

    ALERTS_CHANNEL = "pubsub:alerts"
    PREDICTIONS_CHANNEL = "pubsub:predictions"
    SENSOR_CHANNEL = "pubsub:sensors"

    @staticmethod
    def user_session(user_id: str) -> str:
        return f"session:{user_id}"

    @staticmethod
    def feature_cache(sensor_id: str, timestamp: str) -> str:
        return f"feature:{sensor_id}:{timestamp}"

    @staticmethod
    def zone_metrics(zone_id: str) -> str:
        return f"zone:metrics:{zone_id}"

    CITY_SUMMARY = "city:summary:current"


async def cache_set(key: str, value: Any, ttl_seconds: int = 60) -> None:
    client = get_redis()
    serialized = json.dumps(value, default=str)
    await client.setex(key, ttl_seconds, serialized)


async def cache_get(key: str) -> Optional[Any]:
    client = get_redis()
    raw = await client.get(key)
    if raw is None:
        return None
    return json.loads(raw)


async def cache_delete(key: str) -> None:
    client = get_redis()
    await client.delete(key)


async def publish_alert(alert_data: dict) -> None:
    client = get_redis()
    message = json.dumps(alert_data, default=str)
    await client.publish(CacheKeys.ALERTS_CHANNEL, message)
    logger.debug(f"Published alert to Redis channel: {CacheKeys.ALERTS_CHANNEL}")