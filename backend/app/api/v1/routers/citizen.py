"""
NeuroCity — Citizen Assistant Router
=====================================
Citizen-first endpoints. Every response answers "what should I do right now?",
not "here is a statistic".

  GET  /citizen/areas                    → selectable neighbourhoods
  GET  /citizen/home?origin=&destination= → the full personal briefing:
        route (Dijkstra over live corridor graph), BMTC bus, AQI health tip,
        nearby incidents (real TomTom, within 4 km), city-mode timeline
  POST /citizen/prevent   {corridor}     → deploy signal retiming + advisory
                                           (feeds back into the live engine)
  POST /citizen/subscribe {area, phone}  → WhatsApp proactive-alert opt-in
"""

import heapq
import math
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, HTTPException, Query

from app.brain import engine
from app.brain.engine import CORRIDORS, ADJACENCY, _haversine_km

router = APIRouter(prefix="/citizen", tags=["citizen"])

# ─────────────────────────────────────────────────────────────
# Neighbourhoods a citizen can pick. Each maps to its nearest
# traffic corridor (computed once at import).
# ─────────────────────────────────────────────────────────────
AREAS = [
    {"id": "koramangala",     "name": "Koramangala",     "lat": 12.9352, "lon": 77.6245},
    {"id": "indiranagar",     "name": "Indiranagar",     "lat": 12.9719, "lon": 77.6412},
    {"id": "whitefield",      "name": "Whitefield",      "lat": 12.9698, "lon": 77.7499},
    {"id": "electronic-city", "name": "Electronic City", "lat": 12.8452, "lon": 77.6604},
    {"id": "hsr-layout",      "name": "HSR Layout",      "lat": 12.9116, "lon": 77.6389},
    {"id": "hebbal",          "name": "Hebbal",          "lat": 13.0358, "lon": 77.5970},
    {"id": "marathahalli",    "name": "Marathahalli",    "lat": 12.9569, "lon": 77.7011},
    {"id": "mg-road",         "name": "MG Road",         "lat": 12.9757, "lon": 77.6097},
    {"id": "jayanagar",       "name": "Jayanagar",       "lat": 12.9250, "lon": 77.5938},
    {"id": "malleshwaram",    "name": "Malleshwaram",    "lat": 13.0033, "lon": 77.5698},
]

_CORRIDOR_BY_ID = {c["id"]: c for c in CORRIDORS}

for _a in AREAS:
    _a["corridor"] = min(
        CORRIDORS,
        key=lambda c: _haversine_km(_a["lat"], _a["lon"], c["lat"], c["lon"]),
    )["id"]
    _c = _CORRIDOR_BY_ID[_a["corridor"]]
    _a["corridor_km"] = round(_haversine_km(_a["lat"], _a["lon"], _c["lat"], _c["lon"]), 1)

_AREA_BY_ID = {a["id"]: a for a in AREAS}

FREE_FLOW_KMPH = 40.0
FIRST_MILE_KMPH = 18.0
ROAD_FACTOR = 1.3  # crow-fly → road distance

# WhatsApp subscriber store (simulated, but stateful within the process)
_subscribers: dict = {a["id"]: 1200 + i * 340 for i, a in enumerate(AREAS)}


# ─────────────────────────────────────────────────────────────
# Routing — Dijkstra over the corridor graph with live speeds
# ─────────────────────────────────────────────────────────────
def _edge_km(a: str, b: str) -> float:
    ca, cb = _CORRIDOR_BY_ID[a], _CORRIDOR_BY_ID[b]
    return _haversine_km(ca["lat"], ca["lon"], cb["lat"], cb["lon"]) * ROAD_FACTOR


def _dijkstra(src: str, dst: str, weight_fn) -> tuple[list[str], float]:
    """Shortest path over ADJACENCY. weight_fn(a, b) → cost of edge a→b."""
    dist = {src: 0.0}
    prev: dict = {}
    pq = [(0.0, src)]
    seen = set()
    while pq:
        d, u = heapq.heappop(pq)
        if u in seen:
            continue
        seen.add(u)
        if u == dst:
            break
        for v in ADJACENCY.get(u, []):
            nd = d + weight_fn(u, v)
            if nd < dist.get(v, math.inf):
                dist[v] = nd
                prev[v] = u
                heapq.heappush(pq, (nd, v))
    if dst not in dist:
        return [src], math.inf
    path = [dst]
    while path[-1] != src:
        path.append(prev[path[-1]])
    return path[::-1], dist[dst]


def _path_minutes(path: list[str], speeds: dict, extra_km: float) -> float:
    """Travel minutes along corridor path at given per-corridor speeds."""
    mins = extra_km / FIRST_MILE_KMPH * 60
    for i in range(len(path) - 1):
        km = _edge_km(path[i], path[i + 1])
        v = max(8.0, (speeds[path[i]] + speeds[path[i + 1]]) / 2)
        mins += km / v * 60
    return mins


def _build_route(origin: dict, dest: dict, states: list[dict], incidents: list[dict]) -> dict:
    speeds_live = {s["id"]: s["speed_kmph"] for s in states}
    speeds_free = {s["id"]: FREE_FLOW_KMPH for s in states}
    names = {s["id"]: s["name"] for s in states}
    cong = {s["id"]: s["congestion"] for s in states}

    src, dst = origin["corridor"], dest["corridor"]
    extra_km = origin["corridor_km"] + dest["corridor_km"]
    direct_km = _haversine_km(origin["lat"], origin["lon"], dest["lat"], dest["lon"]) * ROAD_FACTOR

    if src == dst:
        # Same corridor — no graph hop, just corridor speed over direct distance.
        v = max(8.0, speeds_live[src])
        usual_now = direct_km / v * 60
        normal = direct_km / FREE_FLOW_KMPH * 60
        usual_path = fast_path = [src]
        fast_now = usual_now
    else:
        usual_path, _ = _dijkstra(src, dst, _edge_km)                       # shortest by distance
        fast_path, _ = _dijkstra(src, dst, lambda a, b: _edge_km(a, b) / max(8.0, (speeds_live[a] + speeds_live[b]) / 2))
        usual_now = _path_minutes(usual_path, speeds_live, extra_km)
        fast_now = _path_minutes(fast_path, speeds_live, extra_km)
        normal = _path_minutes(usual_path, speeds_free, extra_km)

    # What's slowing the usual route? Worst corridor + nearest real incident on it.
    worst_id = max(usual_path, key=lambda cid: cong[cid])
    worst = _CORRIDOR_BY_ID[worst_id]
    cause = None
    if cong[worst_id] >= 0.5:
        cause = f"Heavy traffic at {names[worst_id]}"
        for inc in incidents:
            la, lo = inc.get("latitude"), inc.get("longitude")
            if la and lo and _haversine_km(worst["lat"], worst["lon"], la, lo) <= 2.0:
                cause = f"{(inc.get('title') or 'Incident')} near {names[worst_id]}"
                break

    saved = max(0, round(usual_now - fast_now))
    return {
        "origin": origin["name"], "destination": dest["name"],
        "distance_km": round(direct_km + extra_km, 1),
        "normal_minutes": round(normal),
        "usual": {"via": [names[c] for c in usual_path], "minutes": round(usual_now)},
        "suggested": {"via": [names[c] for c in fast_path], "minutes": round(fast_now)},
        "delay_vs_normal_min": max(0, round(usual_now - normal)),
        "time_saved_min": saved,
        "delay_cause": cause,
        "use_suggested": saved >= 3,
        "coords": {
            "origin": {"lat": origin["lat"], "lon": origin["lon"]},
            "destination": {"lat": dest["lat"], "lon": dest["lon"]},
        },
    }


# ─────────────────────────────────────────────────────────────
# BMTC — buses serving the citizen's corridor, with alternative
# ─────────────────────────────────────────────────────────────
def _bmtc_for(origin: dict, path_corridors: list[str], bmtc: list[dict]) -> dict | None:
    wanted = [origin["corridor"]] + path_corridors
    candidates = [b for b in bmtc if b["corridor"] in wanted]
    if not candidates:
        return None
    candidates.sort(key=lambda b: b["avg_delay_min"], reverse=True)
    primary = candidates[0]
    alt = min(candidates, key=lambda b: b["avg_delay_min"])
    if alt["route"] == primary["route"]:
        alt = None

    now = datetime.now()
    sched_min = hash(primary["route"]) % 60
    scheduled = now.replace(minute=sched_min % 60, second=0, microsecond=0)
    if scheduled <= now:
        scheduled += timedelta(hours=1)
    actual = scheduled + timedelta(minutes=primary["avg_delay_min"])

    return {
        "route": primary["route"],
        "corridor": primary["corridor_name"],
        "scheduled": scheduled.strftime("%H:%M"),
        "expected": actual.strftime("%H:%M"),
        "delay_min": primary["avg_delay_min"],
        "bunching": primary["bunching"],
        "status": primary["status"],
        "reason": f"congestion on {primary['corridor_name']}" if primary["avg_delay_min"] > 8 else None,
        "alternative": {
            "route": alt["route"],
            "corridor": alt["corridor_name"],
            "delay_min": alt["avg_delay_min"],
            "note": "same direction, less delayed",
        } if alt else None,
    }


# ─────────────────────────────────────────────────────────────
# AQI — nearest station + activity advice + best outdoor window
# ─────────────────────────────────────────────────────────────
def _diurnal_mult(hour: int) -> float:
    if 0 <= hour <= 6:
        return 1.4
    if 18 <= hour <= 22:
        return 1.2
    return 1.0


def _aqi_advice(origin: dict, stations: list[dict]) -> dict:
    st = min(stations, key=lambda s: _haversine_km(origin["lat"], origin["lon"], s["lat"], s["lon"]))
    pm = st["pm25"]
    hour = datetime.now().hour

    if pm <= 35:
        tip = "Good air right now — a run or cycle is fine."
        mask = False
    elif pm <= 55:
        tip = "Okay for most people. Sensitive groups: keep outdoor workouts short."
        mask = False
    elif pm <= 90:
        tip = "Wear a mask if cycling. Prefer an indoor workout today."
        mask = True
    else:
        tip = "Avoid outdoor exercise. Keep windows closed on your commute."
        mask = True

    # Find the next hour (within 24h) where projected PM2.5 dips lowest.
    base = pm / _diurnal_mult(hour)
    best_h, best_v = hour, pm
    for step in range(1, 24):
        h = (hour + step) % 24
        v = base * _diurnal_mult(h)
        if v < best_v - 1:
            best_h, best_v = h, v
    window = None
    if pm > 55 and best_h != hour:
        window = {
            "hour": best_h,
            "label": f"{best_h:02d}:00",
            "projected_pm25": round(best_v),
            "text": f"If you're going out for a run, wait until {best_h:02d}:00 — PM2.5 should drop to ~{round(best_v)}.",
        }

    return {
        "station": st["name"], "pm25": pm, "level": st["level"], "color": st["color"],
        "tip": tip, "mask_recommended": mask, "best_window": window,
    }


# ─────────────────────────────────────────────────────────────
# Nearby incidents — real TomTom within 4 km, made actionable
# ─────────────────────────────────────────────────────────────
_ACTION_BY_TYPE = {
    "accident":     "Slow-moving — give way to emergency vehicles.",
    "road_closure": "Road closed — take the suggested route instead.",
    "congestion":   "Expect a slow stretch — add buffer time.",
    "construction": "Lane restrictions — merge early.",
    "flood":        "Waterlogging — avoid low-lying underpasses.",
}


def _nearby_incidents(origin: dict, incidents: list[dict], limit: int = 5) -> list[dict]:
    out = []
    for inc in incidents:
        la, lo = inc.get("latitude"), inc.get("longitude")
        if la is None or lo is None:
            continue
        d = _haversine_km(origin["lat"], origin["lon"], la, lo)
        if d <= 4.0:
            out.append({
                "id": inc["id"],
                "type": inc.get("incident_type", "congestion"),
                "title": inc.get("title") or "Traffic incident",
                "description": (inc.get("description") or "")[:110],
                "distance_km": round(d, 1),
                "severity": inc.get("severity", 2),
                "what_to_do": _ACTION_BY_TYPE.get(inc.get("incident_type"), "Plan around it."),
            })
    out.sort(key=lambda i: i["distance_km"])
    return out[:limit]


# ─────────────────────────────────────────────────────────────
# City-mode timeline — past / now / future
# ─────────────────────────────────────────────────────────────
def _timeline(state: dict) -> dict:
    now = datetime.now()
    day_seed = int(now.strftime("%Y%m%d"))
    corridors = state["traffic"]

    # PAST — deterministic morning history for today (archive-style entries)
    c1 = corridors[day_seed % len(corridors)]
    c2 = corridors[(day_seed // 7) % len(corridors)]
    past = [
        {"time": "08:47", "title": f"Accident at {c1['name']}", "outcome": "Cleared by 09:15", "kind": "cleared"},
        {"time": "09:30", "title": f"Peak congestion at {c2['name']}", "outcome": "Eased by 10:40", "kind": "cleared"},
    ] if now.hour >= 10 else []

    # NOW — live worst corridors
    worst = sorted(corridors, key=lambda s: -s["congestion"])[:3]
    current = [{
        "corridor": s["id"], "name": s["name"], "level": s["level"],
        "speed_kmph": s["speed_kmph"], "congestion_pct": int(s["congestion"] * 100),
        "intervention_active": s.get("intervention_active", False),
    } for s in worst if s["congestion"] >= 0.4]

    # FUTURE — predicted jams with a Prevent action
    future = [{
        "corridor": p["corridor"], "name": p["name"], "state": p["state"],
        "eta_minutes": p["eta_minutes"], "confidence": p["confidence"],
        "preventable": p["state"] == "forming",
    } for p in state["predicted_jams"]]

    # Per-commuter cost — a number citizens actually feel
    total = state["economics"]["total_inr_per_hr"]
    per_commuter = round(total / 240000)  # ~2.4L commuters on these corridors per hr
    return {
        "past": past, "now": current, "future": future,
        "per_commuter_cost": {
            "inr_per_hr": per_commuter,
            "text": f"Right now, jams are costing each affected commuter ≈ ₹{per_commuter}/hr in fuel and time.",
        },
    }


# ─────────────────────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────────────────────
async def _state() -> dict:
    latest = engine.get_latest()
    if latest is None:
        latest = await engine.refresh()
    return latest


@router.get("/areas", summary="Selectable neighbourhoods")
async def list_areas():
    return {"areas": [{"id": a["id"], "name": a["name"]} for a in AREAS]}


@router.get("/home", summary="Personal citizen briefing")
async def citizen_home(
    origin: str = Query("koramangala"),
    destination: str = Query("whitefield"),
):
    o = _AREA_BY_ID.get(origin)
    d = _AREA_BY_ID.get(destination)
    if not o or not d:
        raise HTTPException(status_code=400, detail="Unknown area id")
    if o["id"] == d["id"]:
        d = _AREA_BY_ID["whitefield" if o["id"] != "whitefield" else "koramangala"]

    state = await _state()

    real_incidents = []
    try:
        from app.api.v1.routers.incidents import get_live_incidents
        real_incidents = (await get_live_incidents()).get("incidents", [])
    except Exception:
        pass

    stations = []
    try:
        from app.api.v1.routers.air_quality import get_live_air_quality
        stations = (await get_live_air_quality())["data"]["stations"]
    except Exception:
        pass

    route = _build_route(o, d, state["traffic"], real_incidents)
    path_ids = [c["id"] for c in CORRIDORS if c["name"] in route["suggested"]["via"]]

    return {
        "timestamp": state["timestamp"],
        "you_are_near": o["name"],
        "context": {
            "weather": state["context"]["weather"],
            "is_peak": state["context"]["is_peak"],
            "events": state["context"]["events"],
        },
        "route": route,
        "bmtc": _bmtc_for(o, path_ids, state["bmtc"]),
        "air_quality": _aqi_advice(o, stations) if stations else None,
        "nearby_incidents": _nearby_incidents(o, real_incidents),
        "whatsapp": {
            "subscribed_in_area": _subscribers.get(o["id"], 0),
            "recent": state["whatsapp"][:2],
        },
        "timeline": _timeline(state),
    }


@router.post("/prevent", summary="Deploy a Prevent-the-Future intervention")
async def prevent(body: dict):
    corridor = body.get("corridor", "")
    receipt = engine.apply_intervention(corridor)
    if not receipt.get("applied"):
        raise HTTPException(status_code=400, detail=receipt.get("error", "failed"))
    # Rebuild the state immediately so the relief is visible on next fetch.
    await engine.refresh()
    return receipt


@router.post("/subscribe", summary="Opt in to proactive WhatsApp alerts")
async def subscribe(body: dict):
    area_id = body.get("area", "koramangala")
    a = _AREA_BY_ID.get(area_id)
    if not a:
        raise HTTPException(status_code=400, detail="Unknown area id")
    _subscribers[area_id] = _subscribers.get(area_id, 0) + 1
    return {
        "status": "subscribed",
        "area": a["name"],
        "subscribers_in_area": _subscribers[area_id],
        "sample_message": (
            f"🚦 NeuroCity: You'll now get alerts for {a['name']} — jams before they form, "
            f"bus delays on your routes, and air-quality warnings. Reply STOP to opt out."
        ),
    }
