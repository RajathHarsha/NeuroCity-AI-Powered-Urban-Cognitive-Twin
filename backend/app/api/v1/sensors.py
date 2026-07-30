import httpx
from fastapi import APIRouter
from datetime import datetime, timedelta

router = APIRouter(prefix="/sensors", tags=["sensors"])

OPENAQ_URL = "https://api.openaq.org/v2/latest"

# Simple in-memory cache — use Redis in production
_cache: dict = {}
_cache_ttl: dict = {}

async def fetch_openaq_bengaluru():
    now = datetime.utcnow()
    if _cache.get("aq") and now < _cache_ttl.get("aq", now):
        return _cache["aq"]

    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            OPENAQ_URL,
            params={
                "city": "Bengaluru",
                "country": "IN",
                "parameter": "pm25",
                "limit": 50,
            },
            headers={"X-API-Key": ""}  # free, no key needed
        )
        r.raise_for_status()
        data = r.json()

    _cache["aq"] = data
    _cache_ttl["aq"] = now + timedelta(minutes=5)
    return data

@router.get("/air-quality")
async def get_air_quality():
    """Real PM2.5 data from OpenAQ for Bengaluru."""
    try:
        data = await fetch_openaq_bengaluru()
        readings = data.get("results", [])

        zones_data = []
        for reading in readings:
            for measurement in reading.get("measurements", []):
                if measurement["parameter"] == "pm25":
                    zones_data.append({
                        "location": reading.get("location"),
                        "city": reading.get("city"),
                        "pm25": measurement["value"],
                        "unit": measurement["unit"],
                        "last_updated": measurement["lastUpdated"],
                        "latitude": reading.get("coordinates", {}).get("latitude"),
                        "longitude": reading.get("coordinates", {}).get("longitude"),
                        "source": "OpenAQ",
                    })

        return {
            "timestamp": datetime.utcnow().isoformat(),
            "city": "Bengaluru",
            "count": len(zones_data),
            "readings": zones_data,
        }
    except Exception as e:
        return { "error": str(e), "readings": [] }