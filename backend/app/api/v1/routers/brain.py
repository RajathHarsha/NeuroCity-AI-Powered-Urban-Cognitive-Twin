"""
NeuroCity — City Brain Router
==============================
Public read endpoints over the fused CityState. All return the latest 60s
snapshot; if the engine hasn't ticked yet, they build one on demand so the
endpoint is never empty.
"""

from fastapi import APIRouter, Depends

from app.brain import engine
from app.core.dependencies import require_planner
from app.models.postgres.user import User

router = APIRouter(prefix="/brain", tags=["brain"])


async def _state() -> dict:
    latest = engine.get_latest()
    if latest is None:
        latest = await engine.refresh()
    return latest


@router.get("/citystate", summary="Full fused CityState (traffic, transit, crowd, economics)")
async def city_state():
    return await _state()


@router.get("/events", summary="Correlated compound events (Perfect Storm, Cascade)")
async def correlated_events():
    s = await _state()
    return {
        "timestamp": s["timestamp"],
        "events": s["correlated_events"],
        "predicted_jams": s["predicted_jams"],
        "count": len(s["correlated_events"]),
    }


@router.get("/economics", summary="Economic v2 loss breakdown")
async def economics():
    s = await _state()
    return {"timestamp": s["timestamp"], **s["economics"]}


@router.get("/whatsapp", summary="Proactive WhatsApp alert queue")
async def whatsapp():
    s = await _state()
    return {"timestamp": s["timestamp"], "alerts": s["whatsapp"], "count": len(s["whatsapp"])}


@router.post("/refresh", summary="Force an immediate CityState rebuild")
async def refresh(current_user: User = Depends(require_planner)):
    """
    Rebuild the CityState immediately.

    This was previously an unauthenticated GET. That combination was a
    problem: GET implies safe and idempotent, so link prefetchers, crawlers
    and browser preconnect logic would trigger it, and each call mutates
    server state and issues outbound TomTom and OpenWeather requests. On a
    free API tier that is a quota-exhaustion vector that silently degrades
    the whole live-data layer. It is now POST and requires planner rights.
    """
    s = await engine.refresh()
    return {
        "tick": s["tick"],
        "timestamp": s["timestamp"],
        "events": len(s["correlated_events"]),
        "refreshed_by": current_user.email,
    }
