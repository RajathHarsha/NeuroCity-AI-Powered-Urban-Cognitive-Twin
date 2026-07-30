"""
NeuroCity — City Brain Router
==============================
Public read endpoints over the fused CityState. All return the latest 60s
snapshot; if the engine hasn't ticked yet, they build one on demand so the
endpoint is never empty.
"""

from fastapi import APIRouter

from app.brain import engine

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


@router.get("/refresh", summary="Force an immediate CityState rebuild")
async def refresh():
    s = await engine.refresh()
    return {"tick": s["tick"], "timestamp": s["timestamp"], "events": len(s["correlated_events"])}
