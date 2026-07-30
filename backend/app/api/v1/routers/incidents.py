"""
NeuroCity — Incidents Router
=============================
GET endpoints  → public (optional auth)
POST/PATCH     → requires planner or admin
NEW: /live     → fetches real-time incidents from TomTom API
"""

import hashlib
import httpx
from typing import Optional
from uuid import UUID
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.core.config import settings
from app.db.postgres import get_db
from app.models.postgres.user import User
from app.models.postgres.incident import Incident
from app.core.dependencies import (
    get_current_user_optional,
    get_current_active_user,
    require_planner,
)

router = APIRouter(prefix="/incidents", tags=["incidents"])

# Read the key from Pydantic settings (loads project-root .env). Reading via
# os.getenv fails because the .env is never exported to the OS environment.
def _tomtom_key() -> str:
    return (settings.TOMTOM_API_KEY or "").strip()

# TomTom Incident Details v5 bbox order is minLon,minLat,maxLon,maxLat.
BENGALURU_BBOX = "77.40,12.80,77.80,13.15"

# Cap how many live incidents we surface (Bengaluru often has 300+).
LIVE_INCIDENT_LIMIT = 60

# In-memory cache for TomTom incidents (2 min TTL)
_incidents_cache = {}
_incidents_ttl = {}

# ── TomTom iconCategory → our incident_type ──────────────────
# 1 Accident · 6 Jam · 7 Lane closed · 8 Road closed · 9 Roadworks · 11 Flooding · 14 Broken-down
_TOMTOM_TYPE_MAP = {
    1: "accident",
    6: "congestion",
    7: "road_closure",
    8: "road_closure",
    9: "construction",
    11: "flood",
    14: "accident",
}
# TomTom magnitudeOfDelay (0 unknown · 1 minor · 2 moderate · 3 major · 4 closure)
_TOMTOM_SEVERITY_MAP = {0: 1, 1: 2, 2: 3, 3: 4, 4: 5}


def _first_coordinate(geometry: dict):
    """Return (lat, lon) for the first vertex of a TomTom geometry, or (None, None)."""
    coords = geometry.get("coordinates") or []
    gtype = geometry.get("type")
    try:
        if gtype == "Point":
            lon, lat = coords[0], coords[1]
        else:  # LineString / MultiLineString → dig to the first [lon, lat] pair
            pt = coords
            while pt and isinstance(pt[0], list):
                pt = pt[0]
            lon, lat = pt[0], pt[1]
        return float(lat), float(lon)
    except (IndexError, TypeError, ValueError):
        return None, None


# ─────────────────────────────────────────────────────────────
# LIVE INCIDENTS — from TomTom API
# ─────────────────────────────────────────────────────────────

@router.get("/live", summary="Live incidents from TomTom")
async def get_live_incidents():
    """
    Fetch real-time traffic incidents in Bengaluru from the TomTom Traffic
    Incident Details v5 API. Cached 2 minutes to respect free-tier limits.
    Never raises to the client — returns an empty list on any failure.
    """
    now = datetime.utcnow()
    cache_key = "tomtom_incidents_bengaluru"

    # Return cached if fresh
    if _incidents_cache.get(cache_key) and now < _incidents_ttl.get(cache_key, now):
        return _incidents_cache[cache_key]

    key = _tomtom_key()
    if not key:
        return {
            "timestamp": now.isoformat(),
            "incidents": [],
            "total": 0,
            "source": "no_api_key",
            "error": "TOMTOM_API_KEY not configured in .env",
        }

    fields = (
        "{incidents{type,geometry{type,coordinates},properties"
        "{iconCategory,magnitudeOfDelay,events{description,code,iconCategory},"
        "startTime,endTime,from,to,length,delay,roadNumbers}}}"
    )
    url = "https://api.tomtom.com/traffic/services/5/incidentDetails"
    params = {
        "key": key,
        "bbox": BENGALURU_BBOX,
        "fields": fields,
        "language": "en-GB",
        "timeValidityFilter": "present",
    }

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(url, params=params)
            r.raise_for_status()
            data = r.json()

        parsed = []
        for inc in data.get("incidents", []):
            props = inc.get("properties", {})
            geom = inc.get("geometry", {})
            events = props.get("events") or [{}]
            event = events[0] if events else {}

            icon = props.get("iconCategory")
            mag = props.get("magnitudeOfDelay", 0)
            lat, lon = _first_coordinate(geom)

            frm = props.get("from") or ""
            to = props.get("to") or ""
            base_desc = event.get("description") or "Traffic incident"
            if frm and to:
                description = f"{base_desc} — {frm} → {to}"
            elif frm:
                description = f"{base_desc} — {frm}"
            else:
                description = base_desc

            # Stable id (TomTom v5 omits a public id in this field set)
            raw_id = f"{icon}|{lat}|{lon}|{frm}|{base_desc}"
            inc_id = "tomtom-" + hashlib.md5(raw_id.encode()).hexdigest()[:12]

            parsed.append({
                "id": inc_id,
                "incident_type": _TOMTOM_TYPE_MAP.get(icon, "congestion"),
                "icon_category": icon,
                "title": base_desc,
                "description": description,
                "severity": _TOMTOM_SEVERITY_MAP.get(mag, 2),
                "status": "confirmed",
                "road": frm,
                "latitude": lat,
                "longitude": lon,
                "predicted_at": props.get("startTime"),
                "start_time": props.get("startTime"),
                "end_time": props.get("endTime"),
                "delay_seconds": props.get("delay", 0),
                "length_meters": props.get("length", 0),
                "source": "TomTom",
                "confidence": 90,  # verified live feed
            })

        # Most severe first, capped so the feed/map stay usable.
        parsed.sort(key=lambda i: i["severity"], reverse=True)
        incidents = parsed[:LIVE_INCIDENT_LIMIT]

        payload = {
            "timestamp": now.isoformat(),
            "incidents": incidents,
            "total": len(incidents),
            "total_available": len(parsed),
            "source": "TomTom",
            "bbox": BENGALURU_BBOX,
        }

        _incidents_cache[cache_key] = payload
        _incidents_ttl[cache_key] = now + timedelta(seconds=120)
        return payload

    except httpx.HTTPStatusError as e:
        return {
            "timestamp": now.isoformat(),
            "incidents": [],
            "total": 0,
            "source": "TomTom",
            "error": f"HTTP {e.response.status_code}",
            "detail": e.response.text[:200],
        }
    except Exception as e:
        return {
            "timestamp": now.isoformat(),
            "incidents": [],
            "total": 0,
            "source": "TomTom",
            "error": "fetch_failed",
            "detail": str(e),
        }




# ─────────────────────────────────────────────────────────────
# MERGED — DB + TomTom live incidents
# ─────────────────────────────────────────────────────────────

@router.get("/merged", summary="DB incidents + TomTom live incidents merged")
async def get_merged_incidents(
    db: AsyncSession = Depends(get_db),
):
    """
    Returns DB incidents merged with live TomTom incidents.
    Use this as the primary feed for the incidents page.
    """
    # 1. Get DB incidents
    result = await db.execute(
        select(Incident).order_by(Incident.predicted_at.desc()).limit(50)
    )
    db_incidents = [_incident_to_dict(i) for i in result.scalars().all()]

    # 2. Seed DB if empty so the page is never blank
    if not db_incidents:
        seed_data = [
            {
                "zone_id": None,
                "incident_type": "accident",
                "severity": 4,
                "status": "confirmed",
                "latitude": 12.9698,
                "longitude": 77.7499,
                "description": "Multi-vehicle accident near Whitefield ITPL junction",
                "ml_confidence": 0.91,
            },
            {
                "zone_id": None,
                "incident_type": "congestion",
                "severity": 3,
                "status": "predicted",
                "latitude": 12.9279,
                "longitude": 77.6271,
                "description": "Heavy congestion predicted on Koramangala 80ft Road",
                "ml_confidence": 0.84,
            },
            {
                "zone_id": None,
                "incident_type": "road_closure",
                "severity": 5,
                "status": "confirmed",
                "latitude": 12.9757,
                "longitude": 77.6097,
                "description": "Road closure — MG Road signal failure",
                "ml_confidence": 0.97,
            },
            {
                "zone_id": None,
                "incident_type": "accident",
                "severity": 2,
                "status": "resolved",
                "latitude": 12.8454,
                "longitude": 77.6604,
                "description": "Minor accident cleared — Electronic City Flyover",
                "ml_confidence": 0.78,
            },
        ]
        for s in seed_data:
            inc = Incident(
                incident_type=s["incident_type"],
                severity=s["severity"],
                status=s["status"],
                predicted_at=datetime.now(timezone.utc),
                confirmed_at=datetime.now(timezone.utc) if s["status"] != "predicted" else None,
                resolved_at=datetime.now(timezone.utc) if s["status"] == "resolved" else None,
                latitude=s["latitude"],
                longitude=s["longitude"],
                ml_confidence=s["ml_confidence"],
                description=s["description"],
            )
            db.add(inc)
        await db.commit()
        result = await db.execute(
            select(Incident).order_by(Incident.predicted_at.desc()).limit(50)
        )
        db_incidents = [_incident_to_dict(i) for i in result.scalars().all()]

    # 3. Fetch TomTom live (uses existing cache — no extra API calls)
    live_payload = await get_live_incidents()
    tomtom_incidents = live_payload.get("incidents", [])

    # 4. Tag sources
    for i in db_incidents:
        i["source"] = i.get("source", "NeuroCity ML")

    # Counts reflect the full real-time picture: DB incidents by status plus
    # live TomTom incidents (which are all confirmed, verified events).
    all_for_counts = db_incidents + tomtom_incidents
    return {
        "timestamp": datetime.utcnow().isoformat(),
        "db_incidents": db_incidents,
        "live_incidents": tomtom_incidents,
        "total_db": len(db_incidents),
        "total_live": len(tomtom_incidents),
        "counts": {
            "predicted": sum(1 for i in all_for_counts if i.get("status") == "predicted"),
            "confirmed": sum(1 for i in all_for_counts if i.get("status") == "confirmed"),
            "resolved":  sum(1 for i in all_for_counts if i.get("status") == "resolved"),
        },
    }

# ─────────────────────────────────────────────────────────────
# READ endpoints — public (your existing DB incidents)
# ─────────────────────────────────────────────────────────────

@router.get("", summary="List incidents")
async def list_incidents(
    status_filter: Optional[str] = Query(None, alias="status",
        description="predicted|confirmed|resolved|false_alarm"),
    severity: Optional[int] = Query(None, ge=1, le=5),
    zone_id: Optional[str] = Query(None),
    incident_type: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """List all incidents from database. Public endpoint."""
    conditions = []

    if status_filter:
        conditions.append(Incident.status == status_filter)
    if severity is not None:
        conditions.append(Incident.severity == severity)
    if zone_id:
        conditions.append(Incident.zone_id == zone_id)
    if incident_type:
        conditions.append(Incident.incident_type == incident_type)

    base_query = select(Incident)
    if conditions:
        base_query = base_query.where(and_(*conditions))

    # Count
    count_result = await db.execute(
        select(func.count()).select_from(base_query.subquery())
    )
    total = count_result.scalar() or 0

    # Fetch with pagination
    offset = (page - 1) * page_size
    result = await db.execute(
        base_query.order_by(
            Incident.predicted_at.desc()
        ).offset(offset).limit(page_size)
    )
    incidents = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "incidents": [_incident_to_dict(i) for i in incidents],
    }


@router.get("/{incident_id}", summary="Get single incident")
async def get_incident(
    incident_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Get a single incident. Public endpoint."""
    incident = await _get_incident_or_404(incident_id, db)
    return _incident_to_dict(incident)


# ─────────────────────────────────────────────────────────────
# WRITE endpoints — require auth
# ─────────────────────────────────────────────────────────────

@router.post("", status_code=status.HTTP_201_CREATED, summary="Report an incident")
async def create_incident(
    incident_data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_planner),
):
    """Report a new incident. Planner or Admin only."""
    incident = Incident(
        zone_id=incident_data.get("zone_id"),
        incident_type=incident_data.get("incident_type", "accident"),
        severity=incident_data.get("severity", 3),
        status=incident_data.get("status", "confirmed"),
        predicted_at=datetime.now(timezone.utc),
        confirmed_at=datetime.now(timezone.utc),
        latitude=incident_data.get("latitude"),
        longitude=incident_data.get("longitude"),
        ml_confidence=incident_data.get("ml_confidence"),
        description=incident_data.get("description"),
        operator_notes=incident_data.get("operator_notes"),
    )
    db.add(incident)
    await db.commit()
    await db.refresh(incident)
    return _incident_to_dict(incident)


@router.patch("/{incident_id}", summary="Update an incident")
async def update_incident(
    incident_id: str,
    update_data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_planner),
):
    """Update incident status or notes. Planner or Admin only."""
    incident = await _get_incident_or_404(incident_id, db)

    allowed = {"status", "severity", "operator_notes", "description"}
    for field, value in update_data.items():
        if field in allowed:
            setattr(incident, field, value)

    # Auto-set timestamps
    if update_data.get("status") == "confirmed" and not incident.confirmed_at:
        incident.confirmed_at = datetime.now(timezone.utc)
    if update_data.get("status") == "resolved" and not incident.resolved_at:
        incident.resolved_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(incident)
    return _incident_to_dict(incident)


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

async def _get_incident_or_404(incident_id: str, db: AsyncSession) -> Incident:
    try:
        UUID(incident_id)
        result = await db.execute(
            select(Incident).where(Incident.id == incident_id)
        )
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid incident ID format")

    incident = result.scalar_one_or_none()
    if not incident:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident '{incident_id}' not found",
        )
    return incident


def _incident_to_dict(i: Incident) -> dict:
    return {
        "id": str(i.id),
        "zone_id": str(i.zone_id) if i.zone_id else None,
        "incident_type": i.incident_type,
        "severity": i.severity,
        "status": i.status,
        "predicted_at": i.predicted_at.isoformat() if i.predicted_at else None,
        "confirmed_at": i.confirmed_at.isoformat() if i.confirmed_at else None,
        "resolved_at": i.resolved_at.isoformat() if i.resolved_at else None,
        "latitude": float(i.latitude) if i.latitude else None,
        "longitude": float(i.longitude) if i.longitude else None,
        "ml_confidence": float(i.ml_confidence) if i.ml_confidence else None,
        "shap_values": i.shap_values,
        "description": i.description,
        "operator_notes": i.operator_notes,
        "created_at": i.created_at.isoformat() if i.created_at else None,
    }