"""
NeuroCity WebSocket Router
===========================
Channels: city_pulse | sensor_readings | incidents | alerts

Two problems are fixed here.

1. The broadcasters emitted `random.randint()`.
   The dashboard's live tiles showed numbers with no relationship to anything
   the system had measured or computed. Meanwhile the City Brain was building
   a full fused CityState every 60 seconds and throwing it away. Both
   broadcasters now project the real CityState, and every payload carries a
   `provenance` block so the UI can badge measured vs simulated values.

2. The endpoints were unauthenticated.
   Anyone could open a socket, join any channel, and hold it open. Sockets now
   require a valid access token, enforce an origin allowlist, and are capped
   per client address.

Broadcast is concurrent: the previous implementation awaited each socket in
turn, so a single slow client delayed delivery to every other client.
"""

import asyncio
import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status
from loguru import logger

from app.core.config import settings
from app.core.security import decode_access_token

router = APIRouter()

# Maximum simultaneous sockets from one client address.
MAX_CONNECTIONS_PER_CLIENT = 5
# Maximum total sockets this process will hold.
MAX_TOTAL_CONNECTIONS = 500

CHANNELS = ("city_pulse", "sensor_readings", "incidents", "alerts")


# ─────────────────────────────────────────────────────────────
# Connection manager
# ─────────────────────────────────────────────────────────────

class ConnectionManager:
    def __init__(self) -> None:
        self.channels: Dict[str, Set[WebSocket]] = {c: set() for c in CHANNELS}
        self.per_client: Dict[str, int] = defaultdict(int)

    @property
    def total(self) -> int:
        return sum(len(s) for s in self.channels.values())

    def connect(self, websocket: WebSocket, channel: str, client_key: str) -> None:
        """Register an already-accepted socket. Never calls accept() itself."""
        self.channels.setdefault(channel, set()).add(websocket)
        self.per_client[client_key] += 1

    def disconnect(self, websocket: WebSocket, channel: str, client_key: str) -> None:
        self.channels.get(channel, set()).discard(websocket)
        if self.per_client.get(client_key):
            self.per_client[client_key] -= 1
            if self.per_client[client_key] <= 0:
                self.per_client.pop(client_key, None)

    def move(
        self, websocket: WebSocket, old_channel: str, new_channel: str
    ) -> None:
        self.channels.get(old_channel, set()).discard(websocket)
        self.channels.setdefault(new_channel, set()).add(websocket)

    async def broadcast(self, channel: str, data: dict) -> None:
        """
        Fan out to every subscriber concurrently.

        Sequential awaits meant one slow or half-open client throttled the
        whole channel; with a 10s tick that is enough to stall the dashboard.
        """
        targets = list(self.channels.get(channel, set()))
        if not targets:
            return

        payload = json.dumps(data, default=str)

        async def send(ws: WebSocket) -> Optional[WebSocket]:
            try:
                await asyncio.wait_for(ws.send_text(payload), timeout=5)
                return None
            except Exception:
                return ws  # dead or too slow — drop it

        results = await asyncio.gather(*(send(ws) for ws in targets))
        dead = {ws for ws in results if ws is not None}
        if dead:
            self.channels[channel] -= dead
            logger.debug(f"Dropped {len(dead)} stale sockets from '{channel}'")


manager = ConnectionManager()


# ─────────────────────────────────────────────────────────────
# Auth / admission
# ─────────────────────────────────────────────────────────────

def _client_key(websocket: WebSocket) -> str:
    client = websocket.client
    return client.host if client else "unknown"


def _origin_allowed(websocket: WebSocket) -> bool:
    """
    Browsers do not apply CORS to WebSockets, so the origin must be checked
    explicitly or any site can open a socket against this API.
    """
    origin = websocket.headers.get("origin")
    if origin is None:
        # Non-browser client (CLI, test harness). Token auth still applies.
        return True
    return origin in settings.BACKEND_CORS_ORIGINS


async def _authorize(websocket: WebSocket, token: Optional[str]) -> Optional[dict]:
    """
    Validate a socket before accepting it.

    Returns the token claims on success, or None after closing the socket.
    The token arrives as a query parameter because the browser WebSocket API
    cannot set an Authorization header.
    """
    if not _origin_allowed(websocket):
        logger.warning(
            f"WS rejected: origin {websocket.headers.get('origin')!r} not allowed"
        )
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return None

    if manager.total >= MAX_TOTAL_CONNECTIONS:
        logger.warning("WS rejected: server connection cap reached")
        await websocket.close(code=status.WS_1013_TRY_AGAIN_LATER)
        return None

    if manager.per_client[_client_key(websocket)] >= MAX_CONNECTIONS_PER_CLIENT:
        logger.warning(f"WS rejected: per-client cap for {_client_key(websocket)}")
        await websocket.close(code=status.WS_1013_TRY_AGAIN_LATER)
        return None

    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return None

    claims = decode_access_token(token)
    if claims is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return None

    return claims


# ─────────────────────────────────────────────────────────────
# CityState projections
# ─────────────────────────────────────────────────────────────

def _empty_pulse(reason: str) -> Dict[str, Any]:
    """
    Explicitly-null pulse. Returning zeros here would be indistinguishable
    from a genuinely quiet city, so every field is null and the reason is
    stated.
    """
    return {
        "type": "city_pulse",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": None,
        "provenance": {
            "source": "stale",
            "origin": "City Brain has not produced a CityState yet",
            "detail": reason,
        },
    }


def project_city_pulse(state: Dict[str, Any]) -> Dict[str, Any]:
    """Aggregate the fused CityState into the dashboard's headline tiles."""
    traffic = state.get("traffic", [])
    total_flow = sum(
        int(c.get("capacity", 0) * c.get("congestion", 0)) for c in traffic
    )
    congested = sum(1 for c in traffic if c.get("congestion", 0) >= 0.6)

    return {
        "type": "city_pulse",
        "timestamp": state.get("timestamp"),
        "tick": state.get("tick"),
        "data": {
            "total_flow": total_flow,
            "active_alerts": len(state.get("correlated_events", [])),
            "active_incidents": state.get("real_incident_count", 0),
            "avg_aqi": state.get("air_quality", {}).get("city_pm25"),
            "zones_congested": congested,
            "predicted_jams": len(state.get("predicted_jams", [])),
            "economic_loss_inr_per_hr": state.get("economics", {}).get(
                "total_inr_per_hr"
            ),
        },
        "provenance": {
            # Incident count and AQI are measured; corridor congestion is a
            # rule-based estimate. The UI badges these separately.
            "measured": ["active_incidents", "avg_aqi"],
            "simulated": ["total_flow", "zones_congested", "predicted_jams"],
            "origin": "City Brain CityState (TomTom + OpenWeather + simulators)",
        },
    }


def project_sensor_batch(state: Dict[str, Any]) -> Dict[str, Any]:
    """Per-corridor readings derived from the CityState."""
    readings = []
    pm25 = state.get("air_quality", {}).get("city_pm25")
    for c in state.get("traffic", []):
        readings.append(
            {
                "zone": c.get("name"),
                "corridor_id": c.get("id"),
                "traffic_flow": int(c.get("capacity", 0) * c.get("congestion", 0)),
                "speed_kmph": c.get("speed_kmph"),
                "congestion": c.get("congestion"),
                "level": c.get("level"),
                "pm25": pm25,
                "real_incidents_nearby": c.get("real_incidents_nearby", 0),
                "intervention_active": c.get("intervention_active", False),
                "timestamp": state.get("timestamp"),
            }
        )
    return {
        "type": "sensor_batch",
        "timestamp": state.get("timestamp"),
        "readings": readings,
        "provenance": {
            "measured": ["pm25", "real_incidents_nearby"],
            "simulated": ["traffic_flow", "speed_kmph", "congestion", "level"],
            "origin": "City Brain CityState",
        },
    }


# ─────────────────────────────────────────────────────────────
# Broadcasters
# ─────────────────────────────────────────────────────────────

async def city_pulse_broadcaster() -> None:
    """Push the aggregated CityState every 10 seconds."""
    from app.brain import engine

    while True:
        try:
            await asyncio.sleep(10)
            if not manager.channels.get("city_pulse"):
                continue  # nobody listening — skip the work
            state = engine.get_latest()
            payload = (
                project_city_pulse(state)
                if state
                else _empty_pulse("engine loop has not completed its first tick")
            )
            await manager.broadcast("city_pulse", payload)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            logger.error(f"city_pulse_broadcaster tick failed: {e}")


async def sensor_broadcaster() -> None:
    """Push per-corridor readings every 30 seconds."""
    from app.brain import engine

    while True:
        try:
            await asyncio.sleep(30)
            if not manager.channels.get("sensor_readings"):
                continue
            state = engine.get_latest()
            if not state:
                continue
            await manager.broadcast("sensor_readings", project_sensor_batch(state))
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            logger.error(f"sensor_broadcaster tick failed: {e}")


# ─────────────────────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────────────────────

async def _serve(websocket: WebSocket, channel: str, token: Optional[str]) -> None:
    """Shared socket lifecycle: authorize, accept, register, pump."""
    claims = await _authorize(websocket, token)
    if claims is None:
        return

    await websocket.accept()
    client_key = _client_key(websocket)
    manager.connect(websocket, channel, client_key)
    current = channel

    try:
        await websocket.send_text(
            json.dumps(
                {
                    "type": "connected",
                    "channel": current,
                    "user": claims.get("sub"),
                    "role": claims.get("role"),
                }
            )
        )
        while True:
            try:
                raw = await asyncio.wait_for(websocket.receive_text(), timeout=60)
            except asyncio.TimeoutError:
                await websocket.send_text(json.dumps({"type": "ping"}))
                continue

            # Bound the inbound frame: an unbounded receive_text is a trivial
            # memory-exhaustion vector.
            if len(raw) > 4096:
                await websocket.send_text(
                    json.dumps({"type": "error", "error": "frame too large"})
                )
                continue

            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_text(
                    json.dumps({"type": "error", "error": "invalid JSON"})
                )
                continue

            requested = msg.get("subscribe")
            if requested in CHANNELS:
                manager.move(websocket, current, requested)
                current = requested
                await websocket.send_text(
                    json.dumps({"type": "subscribed", "channel": current})
                )
            elif requested is not None:
                await websocket.send_text(
                    json.dumps({"type": "error", "error": "unknown channel"})
                )
    except WebSocketDisconnect:
        pass
    except Exception as e:  # noqa: BLE001
        logger.debug(f"WS closed with error: {e}")
    finally:
        manager.disconnect(websocket, current, client_key)


@router.websocket("/ws")
async def websocket_main(
    websocket: WebSocket,
    token: Optional[str] = Query(default=None, max_length=4096),
) -> None:
    """
    Main socket. Connect with `/ws?token=<access_token>`, then send
    `{"subscribe": "<channel>"}` to switch channels.
    """
    await _serve(websocket, "city_pulse", token)


@router.websocket("/ws/alerts")
async def websocket_alerts(
    websocket: WebSocket,
    token: Optional[str] = Query(default=None, max_length=4096),
) -> None:
    """Dedicated alerts channel."""
    await _serve(websocket, "alerts", token)
