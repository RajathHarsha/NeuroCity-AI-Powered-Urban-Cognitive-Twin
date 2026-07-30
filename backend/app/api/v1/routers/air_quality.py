"""
NeuroCity — Air Quality Router
================================
GET /air-quality/live → real-time PM2.5 across Bengaluru zones.

Data source priority:
    1. OpenWeatherMap Air Pollution API (if OPENWEATHER_API_KEY is set)
    2. WAQI (if WAQI_TOKEN is set)                  [city-average only]
    3. Realistic simulated Bengaluru data           [always available]

Results are cached for 5 minutes to respect free-tier rate limits.
The endpoint NEVER raises to the client — if a provider fails it falls
back to simulated data so the UI never breaks.
"""

import time
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter
from loguru import logger

from app.core.config import settings

router = APIRouter(prefix="/air-quality", tags=["air-quality"])

# ─────────────────────────────────────────────────────────────
# Bengaluru monitoring zones with baseline PM2.5 (µg/m³).
# Baselines reflect typical relative pollution across the city and
# are used directly in simulated mode, or as per-zone offsets when a
# real city-average reading is available.
# ─────────────────────────────────────────────────────────────
BENGALURU_STATIONS = [
    {"name": "Whitefield",      "lat": 12.9698, "lon": 77.7499, "base": 27},
    {"name": "Malleshwaram",    "lat": 13.0033, "lon": 77.5698, "base": 64},
    {"name": "Koramangala",     "lat": 12.9279, "lon": 77.6271, "base": 48},
    {"name": "MG Road",         "lat": 12.9757, "lon": 77.6097, "base": 55},
    {"name": "Hebbal",          "lat": 13.0358, "lon": 77.5970, "base": 71},
    {"name": "Electronic City", "lat": 12.8454, "lon": 77.6604, "base": 39},
    {"name": "Silk Board",      "lat": 12.9172, "lon": 77.6228, "base": 82},
    {"name": "Jayanagar",       "lat": 12.9250, "lon": 77.5938, "base": 41},
]

_BASELINE_CITY_AVG = sum(s["base"] for s in BENGALURU_STATIONS) / len(BENGALURU_STATIONS)

# ── 5-minute in-memory cache ─────────────────────────────────
_CACHE_TTL_SECONDS = 300
_cache: dict | None = None
_cache_expires_at: float = 0.0


def _aqi_level(pm25: float) -> dict:
    """Classify a PM2.5 value into an AQI band (label + hex color)."""
    if pm25 <= 12:
        return {"label": "Good", "color": "#22c55e"}
    if pm25 <= 35:
        return {"label": "Moderate", "color": "#f59e0b"}
    if pm25 <= 55:
        return {"label": "Unhealthy (Sensitive)", "color": "#f97316"}
    if pm25 <= 150:
        return {"label": "Unhealthy", "color": "#ef4444"}
    if pm25 <= 250:
        return {"label": "Very Unhealthy", "color": "#8b5cf6"}
    return {"label": "Hazardous", "color": "#dc2626"}


def _build_stations(city_avg: float) -> list[dict]:
    """
    Produce per-zone readings. Each zone keeps its baseline *ratio* to the
    city so that a real city-average reading shifts every zone proportionally.
    """
    scale = city_avg / _BASELINE_CITY_AVG if _BASELINE_CITY_AVG else 1.0
    stations = []
    for s in BENGALURU_STATIONS:
        pm25 = round(s["base"] * scale, 1)
        pm10 = round(pm25 * 1.6, 1)  # PM10 is typically ~1.6x PM2.5 here
        level = _aqi_level(pm25)
        stations.append({
            "name": s["name"],
            "lat": s["lat"],
            "lon": s["lon"],
            "pm25": pm25,
            "pm10": pm10,
            "level": level["label"],
            "color": level["color"],
        })
    return stations


def _envelope(stations: list[dict], source: str) -> dict:
    city_avg = round(sum(s["pm25"] for s in stations) / len(stations), 1)
    worst = max(stations, key=lambda s: s["pm25"])
    best = min(stations, key=lambda s: s["pm25"])
    now = datetime.now(timezone.utc)
    return {
        "success": True,
        "data": {
            "fetched_at": now.isoformat(),
            "source": source,
            "city": "Bengaluru",
            "coordinates": {"lat": settings.BENGALURU_LAT, "lon": settings.BENGALURU_LON},
            "city_average_pm25": city_avg,
            "dominant_level": _aqi_level(city_avg),
            "worst_zone": {"name": worst["name"], "pm25": worst["pm25"]},
            "best_zone": {"name": best["name"], "pm25": best["pm25"]},
            "stations": stations,
        },
        "error": None,
        "timestamp": now.isoformat(),
    }


async def _fetch_openweather_city_avg() -> float | None:
    """Fetch current PM2.5 at the city center from OpenWeatherMap."""
    if not settings.OPENWEATHER_API_KEY:
        return None
    url = (
        "http://api.openweathermap.org/data/2.5/air_pollution"
        f"?lat={settings.BENGALURU_LAT}&lon={settings.BENGALURU_LON}"
        f"&appid={settings.OPENWEATHER_API_KEY}"
    )
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(url)
            r.raise_for_status()
            data = r.json()
        return float(data["list"][0]["components"]["pm2_5"])
    except Exception as e:  # noqa: BLE001 — any failure → simulated fallback
        logger.warning(f"OpenWeatherMap air-quality fetch failed: {e}")
        return None


@router.get("/live", summary="Live PM2.5 across Bengaluru zones")
async def get_live_air_quality():
    """
    Real-time air quality. Cached 5 minutes. Always returns a usable
    payload — falls back to realistic simulated data when no API key is
    configured or the provider is unreachable.
    """
    global _cache, _cache_expires_at

    now = time.monotonic()
    if _cache is not None and now < _cache_expires_at:
        return _cache

    city_avg = await _fetch_openweather_city_avg()
    if city_avg is not None:
        payload = _envelope(_build_stations(city_avg), source="OpenWeatherMap")
    else:
        payload = _envelope(_build_stations(_BASELINE_CITY_AVG), source="simulated")

    _cache = payload
    _cache_expires_at = now + _CACHE_TTL_SECONDS
    return payload