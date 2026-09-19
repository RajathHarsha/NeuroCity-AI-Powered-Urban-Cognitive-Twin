"""
NeuroCity — City Brain Engine
==============================
Multi-modal fusion. Every 60s the engine fuses REAL data (TomTom incidents,
OpenWeather AQI/weather) with DYNAMIC simulations (BMTC, crowd, signals, BTP
social, WhatsApp) into a single `CityState`, then:

  • predicts jams (ETA + confidence)          — predictive, not reactive
  • detects compound events (Perfect Storm, Cascade)
  • scores Economic v2 loss (fuel+productivity+spillover+BMTC+health+CO₂)
  • drafts proactive WhatsApp alerts BEFORE citizens hit the jam
  • proposes auto-responses (signal retiming, rerouting) for human supervision

Every simulator is deterministic within a 60s tick (seeded by the minute) and
driven by logical triggers — time-of-day, weather, events, and REAL incident
density near each corridor.

PROVENANCE
----------
An earlier revision of this module stated its design goal as: "Frontend can't
tell real from simulated because everything exits through the same CityState."

That property has been deliberately reversed. This is a decision-support tool:
an operator who dispatches an advisory to 48,000 subscribers, or retimes a
signal, must be able to tell a TomTom observation from a rule-based guess.
Erasing that distinction is a safety problem, not a presentation detail.

Every CityState now carries a `provenance` block naming which fields are
measured and which are simulated, and each corridor carries its own
`provenance` tag. The frontend badges them (see frontend/src/lib/provenance.ts).

WHAT IS REAL HERE
-----------------
  measured   TomTom incidents, OpenWeather conditions, WAQI/OpenWeather AQI
  simulated  corridor congestion, BMTC delays, crowd density, signal timings,
             BTP social posts, WhatsApp delivery funnel, economic loss
"""

import hashlib
import math
import random
from datetime import datetime, timezone, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

import httpx
from loguru import logger

from app.core.config import settings

# ─────────────────────────────────────────────────────────────
# Static city model — corridors, adjacency, economics constants
# ─────────────────────────────────────────────────────────────
PEAK_HOURS = {8, 9, 10, 17, 18, 19, 20}

# The corridor model is Bengaluru-specific, so "peak hour" must be evaluated
# in Bengaluru time. Previously this module mixed datetime.now() (server-local)
# with datetime.now(timezone.utc): a server running in UTC computed the
# morning peak 5.5 hours late.
CITY_TZ = ZoneInfo("Asia/Kolkata")


def city_now() -> datetime:
    """Current wall-clock time in the modelled city."""
    return datetime.now(CITY_TZ)

CORRIDORS = [
    {"id": "silk_board",     "name": "Silk Board",        "lat": 12.9172, "lon": 77.6228, "capacity": 6000, "bmtc": ["333", "356"], "subs": 48000},
    {"id": "orr_marathahalli","name": "ORR Marathahalli",  "lat": 12.9560, "lon": 77.6970, "capacity": 7000, "bmtc": ["500D"],       "subs": 39000},
    {"id": "hebbal",         "name": "Hebbal Flyover",    "lat": 13.0358, "lon": 77.5970, "capacity": 6500, "bmtc": ["290"],        "subs": 31000},
    {"id": "kr_puram",       "name": "KR Puram",          "lat": 12.9970, "lon": 77.7030, "capacity": 6000, "bmtc": ["314"],        "subs": 28000},
    {"id": "ecity",          "name": "Electronic City",   "lat": 12.8452, "lon": 77.6604, "capacity": 7000, "bmtc": ["356", "360"], "subs": 42000},
    {"id": "mg_road",        "name": "MG Road",           "lat": 12.9757, "lon": 77.6097, "capacity": 5000, "bmtc": ["138"],        "subs": 52000, "venue": "Chinnaswamy Stadium"},
    {"id": "whitefield",     "name": "Whitefield ORR",    "lat": 12.9698, "lon": 77.7499, "capacity": 6500, "bmtc": ["333E"],       "subs": 36000},
    {"id": "tin_factory",    "name": "Tin Factory",       "lat": 12.9990, "lon": 77.6690, "capacity": 5500, "bmtc": ["319"],        "subs": 25000},
]

ADJACENCY = {
    "silk_board": ["ecity", "orr_marathahalli"],
    "orr_marathahalli": ["silk_board", "kr_puram", "whitefield"],
    "hebbal": ["kr_puram", "tin_factory"],
    "kr_puram": ["orr_marathahalli", "tin_factory", "hebbal"],
    "ecity": ["silk_board"],
    "mg_road": ["tin_factory"],
    "whitefield": ["orr_marathahalli", "kr_puram"],
    "tin_factory": ["kr_puram", "hebbal", "mg_road"],
}

# Economics v2 constants (₹, per hour unless noted)
VOT_PER_PERSON = 120.0        # value of time, ₹/person/hr
OCCUPANCY = 1.6               # persons per vehicle
FUEL_PRICE = 100.0            # ₹/litre
IDLE_LITRES_PER_HR = 0.9      # litres burned idling per vehicle-hour
CO2_KG_PER_LITRE = 2.31
CO2_SOCIAL_COST = 3.5         # ₹/kg CO₂
BUS_OCCUPANCY = 45


def _minute_seed() -> int:
    return int(datetime.now(timezone.utc).timestamp() // 60)


# ── Active interventions (Prevent-the-Future) ────────────────
# corridor_id → {applied_at, action}. While active (30 min) the corridor's
# congestion is genuinely reduced, so citizens SEE the effect of prevention.
_interventions: dict = {}
INTERVENTION_TTL_MIN = 30
INTERVENTION_RELIEF = 0.12


def apply_intervention(corridor_id: str) -> dict:
    """
    Deploy signal retiming + advisory on a corridor, and fork a counterfactual.

    The intervention still applies INTERVENTION_RELIEF, which remains an
    ASSUMED effect rather than a measured one. What changes here is that the
    assumption is no longer invisible: opening a trial starts a parallel
    "ghost" timeline of the same corridor with no intervention applied, so the
    claimed benefit can be compared against a stated alternative and, over
    enough trials, replaced by an estimate with a confidence interval.

    See app/brain/counterfactual.py.
    """
    from app.brain.counterfactual import counterfactual_engine

    c = next((x for x in CORRIDORS if x["id"] == corridor_id), None)
    if c is None:
        return {"applied": False, "error": f"unknown corridor '{corridor_id}'"}

    now = datetime.now(timezone.utc)
    _interventions[corridor_id] = {"applied_at": now, "action": "signal_retime+advisory"}

    # Congestion immediately before the intervention: the pre-period baseline.
    congestion_before = 0.0
    if _latest:
        for s in _latest.get("traffic", []):
            if s["id"] == corridor_id:
                congestion_before = float(s.get("congestion", 0.0))
                break

    trial = counterfactual_engine.open_trial(
        corridor_id=corridor_id,
        corridor_name=c["name"],
        action="signal_retime+advisory",
        congestion_before=congestion_before,
        assumed_relief=INTERVENTION_RELIEF,
        ttl_minutes=INTERVENTION_TTL_MIN,
        capacity=c["capacity"],
        subscribers=c["subs"],
    )

    return {
        "applied": True,
        "corridor": corridor_id,
        "corridor_name": c["name"],
        "action": "Green signal extended + WhatsApp advisory dispatched",
        "green_before_s": 45,
        "green_after_s": 45 + 25,
        "advisory_recipients": int(c["subs"] * 0.4),
        # Renamed from expected_congestion_drop_pct: this is an assumption
        # the model applies, not a measurement of what happened.
        "assumed_congestion_drop_pct": int(INTERVENTION_RELIEF * 100),
        "effect_is_assumed_not_measured": True,
        "counterfactual_trial_id": trial.trial_id,
        "arm": trial.arm,
        "congestion_before": round(congestion_before, 3),
        "expires_in_min": INTERVENTION_TTL_MIN,
        "applied_at": now.isoformat(),
        "provenance": {
            "source": "simulated",
            "origin": "City Brain intervention model",
            "note": (
                "Track the measured divergence at "
                f"GET /api/v1/brain/counterfactual/{corridor_id}"
            ),
        },
    }


def _active_intervention(corridor_id: str) -> bool:
    iv = _interventions.get(corridor_id)
    if not iv:
        return False
    age = (datetime.now(timezone.utc) - iv["applied_at"]).total_seconds() / 60
    if age > INTERVENTION_TTL_MIN:
        _interventions.pop(corridor_id, None)
        return False
    return True


def _rng(*parts) -> random.Random:
    """
    Deterministic RNG, stable within the current minute AND across restarts.

    The previous implementation seeded from `hash(...)`. Python randomises
    string hashing per process (PYTHONHASHSEED), so the "deterministic"
    guarantee in this module docstring held only until the server restarted.
    blake2b is stable everywhere.
    """
    key = ":".join(str(p) for p in (_minute_seed(), *parts)).encode()
    seed = int.from_bytes(hashlib.blake2b(key, digest_size=8).digest(), "big")
    return random.Random(seed)


def _haversine_km(a_lat, a_lon, b_lat, b_lon) -> float:
    R = 6371
    dlat = math.radians(b_lat - a_lat)
    dlon = math.radians(b_lon - a_lon)
    s = math.sin(dlat / 2) ** 2 + math.cos(math.radians(a_lat)) * math.cos(math.radians(b_lat)) * math.sin(dlon / 2) ** 2
    return 2 * R * math.asin(math.sqrt(s))


# ─────────────────────────────────────────────────────────────
# CONTEXT — time, weather (real if key), events
# ─────────────────────────────────────────────────────────────
async def get_weather() -> dict:
    """Real OpenWeather condition if key present, else a time-seeded simulation."""
    if settings.OPENWEATHER_API_KEY:
        url = (
            "https://api.openweathermap.org/data/2.5/weather"
            f"?lat={settings.BENGALURU_LAT}&lon={settings.BENGALURU_LON}"
            f"&units=metric&appid={settings.OPENWEATHER_API_KEY}"
        )
        try:
            async with httpx.AsyncClient(timeout=6) as client:
                r = await client.get(url)
                r.raise_for_status()
                d = r.json()
            main = (d.get("weather") or [{}])[0].get("main", "Clear").lower()
            return {
                "condition": main,
                "is_rain": main in ("rain", "drizzle", "thunderstorm"),
                "temp": d.get("main", {}).get("temp", 26),
                "source": "OpenWeather",
            }
        except Exception as e:
            logger.warning(f"weather fetch failed: {e}")

    # Simulated: Bengaluru monsoon-ish — more rain in evenings / certain days.
    now = city_now()
    rng = random.Random(now.strftime("%Y%m%d%H"))
    rain_chance = 0.35 if 15 <= now.hour <= 21 else 0.12
    is_rain = rng.random() < rain_chance
    return {
        "condition": "rain" if is_rain else "clear",
        "is_rain": is_rain,
        "temp": 24 if is_rain else 28,
        "source": "simulated",
    }


def active_events(now: datetime) -> list[dict]:
    """
    Event-aware layer. Deterministic schedule (no real feed): weekend evenings
    trigger a match/concert at Chinnaswamy (MG Road), festivals bump markets.
    """
    events = []
    dow = now.weekday()
    hour = now.hour
    # Cricket / concert at Chinnaswamy on Fri/Sat/Sun evenings
    if dow in (4, 5, 6) and 17 <= hour <= 22:
        events.append({
            "name": "Match at Chinnaswamy Stadium",
            "venue": "Chinnaswamy Stadium",
            "corridor_id": "mg_road",
            "lat": 12.9788, "lon": 77.5996,
            "crowd_multiplier": 1.9,
            "congestion_bump": 0.22,
        })
    # Weekday office lunch surge near ORR tech parks
    if dow < 5 and 12 <= hour <= 14:
        events.append({
            "name": "Tech-park lunch surge",
            "venue": "ORR Tech Corridor",
            "corridor_id": "orr_marathahalli",
            "lat": 12.9560, "lon": 77.6970,
            "crowd_multiplier": 1.3,
            "congestion_bump": 0.08,
        })
    return events


def build_context(weather: dict, events: list[dict]) -> dict:
    now = city_now()
    hour = now.hour
    dow = now.weekday()
    is_weekend = dow in (5, 6)
    is_peak = hour in PEAK_HOURS
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "hour": hour,
        "day_of_week": dow,
        "is_weekend": is_weekend,
        "is_peak": is_peak,
        "weather": weather,
        "events": events,
    }


# ─────────────────────────────────────────────────────────────
# TRAFFIC — congestion fused from time + weather + events + REAL incidents
# ─────────────────────────────────────────────────────────────
def _time_congestion(hour: int, is_weekend: bool) -> float:
    if hour in PEAK_HOURS:
        base = 0.82
    elif 22 <= hour or hour < 6:
        base = 0.15
    else:
        base = 0.45
    if is_weekend:
        base *= 0.7
    return base


def corridor_states(ctx: dict, real_incidents: list[dict]) -> list[dict]:
    hour = ctx["hour"]
    is_weekend = ctx["is_weekend"]
    is_rain = ctx["weather"]["is_rain"]
    events = {e["corridor_id"]: e for e in ctx["events"]}

    states = []
    for c in CORRIDORS:
        rng = _rng("corr", c["id"])
        cong = _time_congestion(hour, is_weekend)
        # Weather: rain adds ~30%
        if is_rain:
            cong += 0.30 * cong
        # Event proximity bump
        ev = events.get(c["id"])
        if ev:
            cong += ev["congestion_bump"]
        # REAL TomTom overlay — count incidents within 1.8km
        nearby = 0
        for inc in real_incidents:
            lat, lon = inc.get("latitude"), inc.get("longitude")
            if lat is None or lon is None:
                continue
            if _haversine_km(c["lat"], c["lon"], lat, lon) <= 1.8:
                nearby += 1
        cong += min(0.20, nearby * 0.04)
        cong += (rng.random() - 0.5) * 0.03  # tiny jitter
        # Prevent-the-Future feedback loop: an active intervention relieves
        # the corridor by an ASSUMED amount (see apply_intervention).
        intervened = _active_intervention(c["id"])
        if intervened:
            cong -= INTERVENTION_RELIEF
        cong = max(0.05, min(1.0, cong))

        free_speed = 52
        speed = round(free_speed * (1 - cong * 0.82), 1)

        # Predictive: is a jam forming? compare to next-hour time-baseline.
        next_base = _time_congestion((hour + 1) % 24, is_weekend)
        rising = next_base > _time_congestion(hour, is_weekend)
        predicted = None
        if cong >= 0.8:
            predicted = {"state": "jam_now", "eta_minutes": 0,
                         "confidence": min(96, 80 + nearby * 3)}
        elif cong >= 0.5 and rising:
            eta = int((0.8 - cong) / max(0.01, (next_base - _time_congestion(hour, is_weekend))) * 60)
            eta = max(6, min(55, eta))
            predicted = {"state": "forming", "eta_minutes": eta,
                         "confidence": min(94, 70 + int(cong * 25) + nearby * 2)}

        level = ("severe" if cong >= 0.8 else "heavy" if cong >= 0.6
                 else "moderate" if cong >= 0.4 else "free")

        # Counterfactual ("ghost") value: what this corridor would read if no
        # intervention had been applied. When nothing is active the two
        # branches coincide, which is the correct and honest result.
        ghost_cong = min(1.0, cong + INTERVENTION_RELIEF) if intervened else cong
        ghost_speed = round(free_speed * (1 - ghost_cong * 0.82), 1)

        states.append({
            "id": c["id"], "name": c["name"], "lat": c["lat"], "lon": c["lon"],
            "congestion": round(cong, 3), "level": level, "speed_kmph": speed,
            "real_incidents_nearby": nearby, "predicted_jam": predicted,
            "event": ev["name"] if ev else None, "capacity": c["capacity"],
            "bmtc_routes": c["bmtc"], "subscribers": c["subs"],
            "intervention_active": intervened,
            "counterfactual": {
                "congestion": round(ghost_cong, 3),
                "speed_kmph": ghost_speed,
                "divergence": round(ghost_cong - cong, 3),
            },
            "provenance": {
                # Incident counts come from a real feed; everything else on
                # this corridor is modelled.
                "measured": ["real_incidents_nearby"],
                "simulated": [
                    "congestion", "speed_kmph", "level", "predicted_jam",
                ],
                "origin": "City Brain corridor model",
            },
        })
    return states


# ─────────────────────────────────────────────────────────────
# SIMULATORS — BMTC, crowd, signals, BTP social, WhatsApp
# ─────────────────────────────────────────────────────────────
def sim_bmtc(states: list[dict], ctx: dict) -> list[dict]:
    """Bus movement with peak bunching + rain delay, correlated to corridor congestion."""
    is_rain = ctx["weather"]["is_rain"]
    out = []
    for s in states:
        for route in s["bmtc_routes"]:
            rng = _rng("bmtc", route)
            base_delay = 2 + s["congestion"] * 18            # congestion-driven
            if is_rain:
                base_delay *= 1.20                            # +20% in rain
            buses = 3 + int(s["congestion"] * 6)
            bunching = s["congestion"] > 0.7                  # buses clump when slow
            delay = round(base_delay + rng.random() * 3, 1)
            out.append({
                "route": route, "corridor": s["id"], "corridor_name": s["name"],
                "buses_active": buses, "avg_delay_min": delay,
                "bunching": bunching,
                "passengers_affected": buses * BUS_OCCUPANCY,
                "status": "delayed" if delay > 8 else "on_time",
            })
    return out


def sim_crowd(ctx: dict, states: list[dict]) -> list[dict]:
    """Crowd density + stampede risk near hotspots — event/time/weather aware."""
    hour = ctx["hour"]
    events = {e["corridor_id"]: e for e in ctx["events"]}
    hotspots = [
        {"id": "majestic_metro", "name": "Majestic Metro", "corridor": "mg_road", "base": 0.55},
        {"id": "chinnaswamy", "name": "Chinnaswamy Stadium", "corridor": "mg_road", "base": 0.25},
        {"id": "silk_board_bus", "name": "Silk Board Bus Stand", "corridor": "silk_board", "base": 0.5},
        {"id": "kr_market", "name": "KR Market", "corridor": "mg_road", "base": 0.45},
    ]
    out = []
    for h in hotspots:
        rng = _rng("crowd", h["id"])
        d = h["base"]
        if hour in PEAK_HOURS:
            d += 0.25
        ev = events.get(h["corridor"])
        if ev:
            d *= ev["crowd_multiplier"]
        d += (rng.random() - 0.5) * 0.05
        d = max(0.05, min(1.0, d))
        risk = "critical" if d >= 0.85 else "high" if d >= 0.7 else "moderate" if d >= 0.5 else "low"
        out.append({
            "id": h["id"], "name": h["name"], "corridor": h["corridor"],
            "density": round(d, 3), "stampede_risk": risk,
            "estimated_people": int(d * 4200),
            "trigger": ev["name"] if ev else ("peak hour" if hour in PEAK_HOURS else "baseline"),
        })
    return out


def sim_signals(states: list[dict]) -> list[dict]:
    """Smart-signal retiming: extend green on congested corridors (before/after)."""
    out = []
    for s in states:
        if s["congestion"] < 0.55:
            continue
        before = 45
        extra = int(s["congestion"] * 40)
        after = before + extra
        cleared = int(s["capacity"] * s["congestion"] * 0.08)
        out.append({
            "corridor": s["id"], "corridor_name": s["name"],
            "green_before_s": before, "green_after_s": after,
            "extra_vehicles_cleared": cleared,
            "auto_applied": s["congestion"] >= 0.75,   # auto-response, human supervises
        })
    return out


def sim_btp_social(real_incidents: list[dict], states: list[dict]) -> list[dict]:
    """BTP-style social posts that CORRELATE with real incidents / worst corridors."""
    posts = []
    worst = sorted(states, key=lambda s: s["congestion"], reverse=True)[:2]
    for s in worst:
        if s["congestion"] < 0.6:
            continue
        posts.append({
            "handle": "@blrcitytraffic",
            "text": f"#BTPTrafficAlert Heavy movement near {s['name']}. "
                    f"Avg speed {s['speed_kmph']} km/h. Please use alternate routes.",
            "corridor": s["id"], "verified_by": "correlated with live sensors",
        })
    # A real closure → a BTP post
    for inc in real_incidents[:1]:
        if (inc.get("incident_type") == "road_closure"):
            posts.append({
                "handle": "@blrcitytraffic",
                "text": f"#BTPTrafficAlert Road closure: {inc.get('description','')[:90]}",
                "corridor": None, "verified_by": "TomTom live",
            })
    return posts


def sim_whatsapp(predicted_jams: list[dict], correlated: list[dict], ctx: dict) -> list[dict]:
    """Proactive alerts sent BEFORE citizens hit the jam. Simulated delivery funnel."""
    alerts = []
    now = datetime.now(timezone.utc)
    triggers = []
    for pj in predicted_jams:
        if pj["predicted_jam"] and pj["predicted_jam"]["state"] == "forming":
            triggers.append((pj, "predicted"))
    for ev in correlated:
        triggers.append((ev, "correlated"))

    for item, kind in triggers[:6]:
        rng = _rng("wa", item.get("id"), kind)
        subs = item.get("subscribers", 30000)
        recipients = int(subs * (0.35 + rng.random() * 0.25))
        delivered = int(recipients * (0.9 + rng.random() * 0.08))
        opened = int(delivered * (0.45 + rng.random() * 0.25))
        if kind == "predicted":
            eta = item["predicted_jam"]["eta_minutes"]
            msg = (f"🚦 NeuroCity: Jam forming at {item['name']} in ~{eta} min "
                   f"({item['predicted_jam']['confidence']}% likely). Leave now or reroute.")
        else:
            msg = f"⚠️ NeuroCity: {item['title']} — {item.get('suggested_action','avoid the area')}."
        alerts.append({
            "id": f"wa-{item.get('id')}-{kind}",
            "corridor": item.get("id"),
            "message": msg, "kind": kind,
            "recipients": recipients, "delivered": delivered, "opened": opened,
            "open_rate": round(opened / max(1, delivered) * 100, 1),
            "sent_at": (now - timedelta(seconds=rng.randint(5, 90))).isoformat(),
            "status": "sent",
        })
    return alerts


# ─────────────────────────────────────────────────────────────
# CORRELATION — Perfect Storm, Cascade
# ─────────────────────────────────────────────────────────────
def correlate(states: list[dict], ctx: dict, economics_fn) -> list[dict]:
    by_id = {s["id"]: s for s in states}
    is_rain = ctx["weather"]["is_rain"]
    is_peak = ctx["is_peak"]
    events = []

    for s in states:
        # PERFECT STORM: peak + rain + (real incident OR heavy congestion)
        if is_peak and is_rain and (s["real_incidents_nearby"] > 0 or s["congestion"] >= 0.8):
            events.append({
                "id": f"storm-{s['id']}", "type": "perfect_storm",
                "title": f"Perfect Storm at {s['name']}",
                "corridors": [s["id"]], "name": s["name"], "subscribers": s["subscribers"],
                "severity": "critical",
                "why": f"Peak hour + rain + {s['real_incidents_nearby']} live incidents, "
                       f"congestion {int(s['congestion']*100)}%",
                "impact_inr_per_hr": economics_fn(s),
                "suggested_action": f"Retime {s['name']} signals + reroute via adjacent corridors",
                "auto_response": "Signal green extended; WhatsApp advisory queued",
                "confidence": 92,
            })

    # CASCADE: a jammed corridor whose neighbours are also rising
    for s in states:
        if s["congestion"] >= 0.85:
            spreading = [by_id[n]["name"] for n in ADJACENCY.get(s["id"], [])
                         if n in by_id and by_id[n]["congestion"] >= 0.6]
            if spreading:
                events.append({
                    "id": f"cascade-{s['id']}", "type": "cascade_failure",
                    "title": f"Cascade spreading from {s['name']}",
                    "corridors": [s["id"]] + ADJACENCY.get(s["id"], []),
                    "name": s["name"], "subscribers": s["subscribers"],
                    "severity": "high",
                    "why": f"{s['name']} at {int(s['congestion']*100)}% is backing up "
                           f"into {', '.join(spreading)}",
                    "impact_inr_per_hr": economics_fn(s),
                    "suggested_action": f"Hold inflow to {s['name']}; divert to ring road",
                    "auto_response": "Adaptive signal coordination engaged",
                    "confidence": 85,
                })
    return events


# ─────────────────────────────────────────────────────────────
# ECONOMICS v2 — fuel + productivity + spillover + BMTC + health + CO₂
# ─────────────────────────────────────────────────────────────
def economics_for_corridor(s: dict, pm25: float, bmtc: list[dict]) -> dict:
    cong = s["congestion"]
    vehicles = s["capacity"] * cong
    delay_hr = cong * 0.5                       # up to 30 min/vehicle
    productivity = vehicles * delay_hr * OCCUPANCY * VOT_PER_PERSON
    fuel_litres = vehicles * delay_hr * IDLE_LITRES_PER_HR
    fuel = fuel_litres * FUEL_PRICE
    co2 = fuel_litres * CO2_KG_PER_LITRE * CO2_SOCIAL_COST
    health = pm25 * vehicles * 0.02             # AQI-linked exposure proxy
    bus_delay = sum(b["passengers_affected"] * (b["avg_delay_min"] / 60) * VOT_PER_PERSON
                    for b in bmtc if b["corridor"] == s["id"])
    spillover = 0.15 * productivity
    total = productivity + fuel + co2 + health + bus_delay + spillover
    return {
        "productivity": round(productivity), "fuel": round(fuel), "co2": round(co2),
        "health": round(health), "bmtc_penalty": round(bus_delay),
        "spillover": round(spillover), "total": round(total),
    }


# ─────────────────────────────────────────────────────────────
# BUILD — the single CityState object
# ─────────────────────────────────────────────────────────────
async def build_city_state() -> dict:
    # REAL data (reuse cached endpoint functions — no extra API calls)
    real_incidents = []
    pm25 = 55.0
    try:
        from app.api.v1.routers.incidents import get_live_incidents
        payload = await get_live_incidents()
        real_incidents = payload.get("incidents", [])
    except Exception as e:
        logger.warning(f"brain: incidents fetch failed: {e}")
    try:
        from app.api.v1.routers.air_quality import get_live_air_quality
        aq = await get_live_air_quality()
        pm25 = aq["data"]["city_average_pm25"]
    except Exception as e:
        logger.warning(f"brain: aqi fetch failed: {e}")

    weather = await get_weather()
    now = city_now()
    events = active_events(now)
    ctx = build_context(weather, events)

    states = corridor_states(ctx, real_incidents)
    bmtc = sim_bmtc(states, ctx)

    def econ(s):
        return economics_for_corridor(s, pm25, bmtc)["total"]

    correlated = correlate(states, ctx, econ)
    predicted = [s for s in states if s["predicted_jam"]]
    whatsapp = sim_whatsapp(predicted, correlated, ctx)
    crowd = sim_crowd(ctx, states)
    signals = sim_signals(states)
    social = sim_btp_social(real_incidents, states)

    # Economic v2 breakdown, city-wide
    breakdown = {"productivity": 0, "fuel": 0, "co2": 0, "health": 0, "bmtc_penalty": 0, "spillover": 0, "total": 0}
    for s in states:
        e = economics_for_corridor(s, pm25, bmtc)
        for k in breakdown:
            breakdown[k] += e[k]
        s["economic_loss_inr_per_hr"] = e["total"]

    return {
        "timestamp": ctx["timestamp"],
        "tick": _minute_seed(),
        "context": ctx,
        "traffic": states,
        "predicted_jams": [
            {"corridor": s["id"], "name": s["name"], **s["predicted_jam"]}
            for s in predicted
        ],
        "correlated_events": correlated,
        "bmtc": bmtc,
        "crowd": crowd,
        "signals": signals,
        "btp_social": social,
        "whatsapp": whatsapp,
        "air_quality": {"city_pm25": pm25},
        "provenance": {
            "measured": {
                "incidents": {
                    "source": "TomTom Traffic Incident Details v5",
                    "count": len(real_incidents),
                    "live": bool(settings.TOMTOM_API_KEY),
                },
                "weather": {
                    "source": weather.get("source"),
                    "live": weather.get("source") == "OpenWeather",
                },
                "air_quality": {"source": "OpenWeather/WAQI", "pm25": pm25},
            },
            "simulated": [
                "traffic", "bmtc", "crowd", "signals", "btp_social",
                "whatsapp", "economics", "predicted_jams",
                "correlated_events",
            ],
            "note": (
                "Fields listed under 'simulated' are produced by deterministic "
                "rules, not observed. Do not present them as measurements."
            ),
        },
        "economics": {
            "breakdown": breakdown,
            "total_inr_per_hr": breakdown["total"],
            "total_readable": _inr_readable(breakdown["total"]),
        },
        "real_incident_count": len(real_incidents),
    }


def _inr_readable(v: float) -> str:
    if v >= 1e7:
        return f"₹{v/1e7:.2f} Cr/hr"
    if v >= 1e5:
        return f"₹{v/1e5:.2f} L/hr"
    return f"₹{v:,.0f}/hr"


# ─────────────────────────────────────────────────────────────
# STORE + 60s LOOP
# ─────────────────────────────────────────────────────────────
_latest: Optional[dict] = None


def get_latest() -> Optional[dict]:
    return _latest


async def refresh() -> dict:
    global _latest
    _latest = await build_city_state()
    await _post_tick(_latest)
    return _latest


async def _post_tick(state: dict) -> None:
    """
    Side effects that run after every CityState is built.

    Kept separate from build_city_state so that function stays a pure-ish
    producer, and so a failure in bookkeeping can never prevent the city
    snapshot itself from being published.
    """
    from app.brain.counterfactual import counterfactual_engine
    from app.services.ledger_service import prediction_ledger

    now = datetime.now(timezone.utc)

    # 1. Feed both branches of every open counterfactual trial.
    try:
        for corridor in state.get("traffic", []):
            cf = corridor.get("counterfactual") or {}
            counterfactual_engine.observe(
                corridor["id"],
                at=now,
                actual_congestion=float(corridor.get("congestion", 0.0)),
                actual_speed=float(corridor.get("speed_kmph", 0.0)),
                ghost_congestion=float(cf.get("congestion", corridor.get("congestion", 0.0))),
                ghost_speed=float(cf.get("speed_kmph", corridor.get("speed_kmph", 0.0))),
            )
        counterfactual_engine.retire_expired()
    except Exception as e:  # noqa: BLE001
        logger.warning(f"counterfactual bookkeeping failed: {e}")

    # 2. Score any predictions that have now matured, then record new ones.
    #    Order matters: scoring first means a prediction written this tick is
    #    never scored against the same tick that produced it.
    try:
        scored = await prediction_ledger.score_from_city_state(state)
        written = await prediction_ledger.record_city_state(state)
        if scored or written:
            logger.debug(
                f"Prediction ledger: +{written} recorded, {scored} scored"
            )
    except Exception as e:  # noqa: BLE001
        logger.warning(f"prediction ledger update failed: {e}")


async def run_engine_loop():
    import asyncio

    logger.info("City Brain engine loop started (60s tick)")
    while True:
        try:
            await refresh()
            ev = len(_latest["correlated_events"]) if _latest else 0
            logger.info(
                f"CityState tick {_latest['tick']} · {ev} correlated events · "
                f"{_latest['economics']['total_readable']}"
            )
        except asyncio.CancelledError:
            logger.info("City Brain engine loop cancelled")
            raise
        except Exception as e:  # noqa: BLE001
            # Never let one bad tick kill the loop.
            logger.error(f"City Brain tick failed: {e}")
        await asyncio.sleep(60)
