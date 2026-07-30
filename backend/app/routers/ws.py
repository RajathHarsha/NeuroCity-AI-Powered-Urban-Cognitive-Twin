"""
NeuroCity WebSocket Router
Channels: alerts | sensor_readings | incidents | city_pulse
"""
import asyncio
import json
import random
from datetime import datetime
from typing import Dict, Set
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

router = APIRouter()

# ── Connection manager ──────────────────────────────────────────
class ConnectionManager:
    def __init__(self):
        # channel → set of connected websockets
        self.channels: Dict[str, Set[WebSocket]] = {
            "alerts": set(),
            "sensor_readings": set(),
            "incidents": set(),
            "city_pulse": set(),
        }

    def connect(self, websocket: WebSocket, channel: str):
        """Just add to channel set — accept() is called BEFORE this"""
        self.channels.setdefault(channel, set()).add(websocket)

    def disconnect(self, websocket: WebSocket, channel: str):
        self.channels.get(channel, set()).discard(websocket)

    async def broadcast(self, channel: str, data: dict):
        dead = set()
        for ws in self.channels.get(channel, set()):
            try:
                await ws.send_text(json.dumps(data))
            except Exception:
                dead.add(ws)
        self.channels[channel] -= dead


manager = ConnectionManager()


# ── City pulse broadcaster (runs as background task) ────────────
async def city_pulse_broadcaster():
    """Broadcast aggregated city metrics every 10 seconds."""
    while True:
        await asyncio.sleep(10)
        pulse = {
            "type": "city_pulse",
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "total_flow": random.randint(18000, 26000),
                "active_alerts": random.randint(0, 5),
                "active_incidents": random.randint(0, 3),
                "avg_aqi": round(random.uniform(40, 120), 1),
                "zones_congested": random.randint(0, 4),
            },
        }
        await manager.broadcast("city_pulse", pulse)


# ── Sensor readings broadcaster ─────────────────────────────────
async def sensor_broadcaster():
    """Push sensor updates every 30 seconds."""
    BENGALURU_ZONES = [
        "Whitefield", "Koramangala", "Indiranagar",
        "MG Road", "Hebbal", "Electronic City",
    ]
    while True:
        await asyncio.sleep(30)
        readings = []
        for zone in BENGALURU_ZONES:
            readings.append({
                "zone": zone,
                "traffic_flow": random.randint(800, 3200),
                "pm25": round(random.uniform(25, 150), 1),
                "crowd_density": round(random.uniform(0.1, 0.95), 2),
                "timestamp": datetime.utcnow().isoformat(),
            })
        await manager.broadcast(
            "sensor_readings",
            {"type": "sensor_batch", "readings": readings},
        )


# ── WebSocket endpoints ──────────────────────────────────────────
@router.websocket("/ws")
async def websocket_main(websocket: WebSocket):
    """
    Main WebSocket endpoint.
    Client sends: {"subscribe": "city_pulse"} to pick a channel.
    Default channel: city_pulse
    """
    channel = "city_pulse"
    
    # CRITICAL: Accept ONCE here, before anything else
    await websocket.accept()
    
    # Now just add to manager (NO accept() inside manager.connect)
    manager.connect(websocket, channel)
    
    try:
        # Send welcome
        await websocket.send_text(
            json.dumps({"type": "connected", "channel": channel})
        )
        while True:
            try:
                msg = await asyncio.wait_for(websocket.receive_text(), timeout=60)
                data = json.loads(msg)
                if "subscribe" in data and data["subscribe"] in manager.channels:
                    manager.disconnect(websocket, channel)
                    channel = data["subscribe"]
                    manager.connect(websocket, channel)
                    await websocket.send_text(
                        json.dumps({"type": "subscribed", "channel": channel})
                    )
            except asyncio.TimeoutError:
                # Send heartbeat ping
                await websocket.send_text(json.dumps({"type": "ping"}))
    except WebSocketDisconnect:
        manager.disconnect(websocket, channel)
    except Exception:
        manager.disconnect(websocket, channel)


@router.websocket("/ws/alerts")
async def websocket_alerts(websocket: WebSocket):
    """Dedicated alerts channel — instant push when new alert created."""
    # CRITICAL: Accept ONCE here
    await websocket.accept()
    
    # Just add to manager, no accept()
    manager.connect(websocket, "alerts")
    
    try:
        await websocket.send_text(
            json.dumps({"type": "connected", "channel": "alerts"})
        )
        while True:
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=60)
            except asyncio.TimeoutError:
                await websocket.send_text(json.dumps({"type": "ping"}))
    except WebSocketDisconnect:
        manager.disconnect(websocket, "alerts")
    except Exception:
        manager.disconnect(websocket, "alerts")