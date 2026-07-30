import httpx
import os
from fastapi import APIRouter
from datetime import datetime, timedelta

router = APIRouter(prefix="/traffic", tags=["traffic"])
TOMTOM_KEY = os.getenv("TOMTOM_API_KEY", "")

# All 10 Bengaluru zone centers
ZONE_CENTERS = [
    { "zone_code": "ZONE_01", "name": "Whitefield",      "lat": 12.9698, "lon": 77.7499 },
    { "zone_code": "ZONE_02", "name": "Koramangala",     "lat": 12.9279, "lon": 77.6271 },
    { "zone_code": "ZONE_03", "name": "Indiranagar",     "lat": 12.9784, "lon": 77.6408 },
    { "zone_code": "ZONE_04", "name": "Electronic City", "lat": 12.8454, "lon": 77.6604 },
    { "zone_code": "ZONE_05", "name": "MG Road",         "lat": 12.9757, "lon": 77.6097 },
    { "zone_code": "ZONE_06", "name": "Jayanagar",       "lat": 12.9308, "lon": 77.5838 },
    { "zone_code": "ZONE_07", "name": "Marathahalli",    "lat": 12.9591, "lon": 77.6974 },
    { "zone_code": "ZONE_08", "name": "Hebbal",          "lat": 13.0358, "lon": 77.5970 },
    { "zone_code": "ZONE_09", "name": "JP Nagar",        "lat": 12.9068, "lon": 77.5857 },
    { "zone_code": "ZONE_10", "name": "Malleshwaram",    "lat": 13.0035, "lon": 77.5709 },
]

_traffic_cache = {}
_traffic_ttl = {}

async def fetch_tomtom_flow(lat: float, lon: float) -> dict:
    """Fetch traffic flow data from TomTom API."""
    url = (
        f"https://api.tomtom.com/traffic/services/4/flowSegmentData"
        f"/absolute/10/json?key={TOMTOM_KEY}&point={lat},{lon}&unit=KMPH"
    )
    async with httpx.AsyncClient(timeout=8) as client:
        r = await client.get(url)
        r.raise_for_status()
        return r.json()

@router.get("/live")
async def get_live_traffic():
    """Live traffic flow per zone from TomTom. Cached 5 min to stay under free tier."""
    now = datetime.utcnow()
    cache_key = "traffic_all"

    # Return cached data if fresh (< 5 min old)
    if _traffic_cache.get(cache_key) and now < _traffic_ttl.get(cache_key, now):
        return _traffic_cache[cache_key]

    results = []
    for zone in ZONE_CENTERS:
        try:
            data = await fetch_tomtom_flow(zone["lat"], zone["lon"])
            fd = data.get("flowSegmentData", {})
            current_speed = fd.get("currentSpeed", 0)
            free_flow = fd.get("freeFlowSpeed", 60)
            ratio = current_speed / max(free_flow, 1)
            level = (
                "free_flow" if ratio > 0.8 else
                "moderate" if ratio > 0.5 else
                "heavy" if ratio > 0.3 else
                "severe"
            )
            results.append({
                **zone,
                "current_speed_kmph": current_speed,
                "free_flow_speed_kmph": free_flow,
                "congestion_ratio": round(ratio, 2),
                "congestion_level": level,
                "confidence": fd.get("confidence", 1),
            })
        except Exception as e:
            # Log error but don't fail entire request
            results.append({
                **zone,
                "error": "fetch_failed",
                "error_detail": str(e),
                "current_speed_kmph": 0,
                "free_flow_speed_kmph": 60,
                "congestion_ratio": 0.0,
                "congestion_level": "unknown",
            })

    payload = {
        "timestamp": now.isoformat(),
        "zones": results,
        "source": "TomTom",
        "cache_ttl_seconds": 300,
    }
    _traffic_cache[cache_key] = payload
    _traffic_ttl[cache_key] = now + timedelta(seconds=300)  # 5 min cache
    return payload