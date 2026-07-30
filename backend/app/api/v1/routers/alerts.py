"""
NeuroCity — Alerts Router + WebSocket
========================================
Endpoints:
    GET  /api/v1/alerts               List recent alerts (PUBLIC)
    POST /api/v1/alerts               Create an alert (planner+)
    POST /api/v1/alerts/{id}/acknowledge   Acknowledge an alert
    WS   /api/v1/alerts/ws            WebSocket — real-time alert stream

WebSocket connection:
    ws://localhost:8000/api/v1/alerts/ws?token=<access_token>

    The client sends this after connecting:
        {"event": "subscribe", "zone_id": "ZONE_01"}  (optional zone filter)

    Server pushes:
        {"event": "alert_created", "payload": {...}, "timestamp": "..."}
"""

import json
from datetime import datetime, timezone
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query, status
from loguru import logger

from app.core.dependencies import (
    get_current_active_user,
    get_current_user_optional,
    require_planner,
)
from app.core.security import decode_access_token
from app.models.postgres.user import User
from app.schemas.alert import (
    AlertCreate, AlertAcknowledge,
    AlertResponse, AlertListResponse, WebSocketMessage,
)

router = APIRouter(prefix="/alerts", tags=["Alerts"])

# ── WebSocket Connection Manager ──────────────────────────────────────────────

class ConnectionManager:
    """
    Manages active WebSocket connections.

    Clients connect to /alerts/ws and receive real-time alert pushes.
    The manager tracks all connections and broadcasts to all of them.
    """

    def __init__(self):
        # List of (websocket, zone_filter) tuples
        # zone_filter=None means receive all alerts
        self.active_connections: List[tuple] = []

    async def connect(
        self, websocket: WebSocket, zone_filter: Optional[str] = None
    ) -> None:
        await websocket.accept()
        self.active_connections.append((websocket, zone_filter))
        logger.info(
            f"WebSocket connected — total: {len(self.active_connections)} | "
            f"zone_filter: {zone_filter}"
        )

    def disconnect(self, websocket: WebSocket) -> None:
        self.active_connections = [
            (ws, zf) for ws, zf in self.active_connections if ws != websocket
        ]
        logger.info(
            f"WebSocket disconnected — remaining: {len(self.active_connections)}"
        )

    async def broadcast(self, message: dict, zone_id: Optional[str] = None) -> None:
        """
        Broadcast a message to all connected clients.
        If zone_id is provided, only send to clients watching that zone.
        """
        message_str = json.dumps(message, default=str)
        disconnected = []

        for websocket, zone_filter in self.active_connections:
            # Send if client wants all alerts OR wants this specific zone
            if zone_filter is None or zone_filter == zone_id:
                try:
                    await websocket.send_text(message_str)
                except Exception:
                    disconnected.append(websocket)

        # Clean up disconnected clients
        for ws in disconnected:
            self.disconnect(ws)

    async def send_to_one(self, websocket: WebSocket, message: dict) -> None:
        """Send a message to one specific client."""
        try:
            await websocket.send_text(json.dumps(message, default=str))
        except Exception:
            self.disconnect(websocket)


# Singleton manager — shared across all requests
manager = ConnectionManager()


# ── HTTP Endpoints ────────────────────────────────────────────────────────────

@router.get(
    "",
    response_model=AlertListResponse,
    summary="List recent alerts",
)
async def list_alerts(
    severity: Optional[str] = Query(None),
    zone_id: Optional[str] = Query(None),
    is_resolved: bool = Query(False),
    limit: int = Query(50, ge=1, le=200),
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> AlertListResponse:
    """
    List recent alerts from MongoDB.
    PUBLIC endpoint — no authentication required.
    """
    try:
        from app.models.mongo.alert import Alert

        # Build conditions list — previous code was overwriting `query` variable
        conditions = [Alert.is_resolved == is_resolved]
        if severity:
            conditions.append(Alert.severity == severity)
        if zone_id:
            conditions.append(Alert.zone_id == zone_id)

        alerts = await Alert.find(*conditions).sort(-Alert.created_at).limit(limit).to_list()

        # ── Seed demo alerts if MongoDB is empty ──────────────────────────
        if not alerts:
            from datetime import timezone
            demo_alerts = [
                Alert(
                    zone_id="ZONE_01",
                    alert_type="congestion_spike",
                    severity="critical",
                    title="Severe congestion — Whitefield ORR",
                    message="Congestion ratio exceeded 0.85 for 18 minutes. Avg speed 12 km/h.",
                    recommended_actions=["Deploy traffic officers", "Activate alternate route advisory"],
                    triggered_by="ml_model",
                    is_acknowledged=False,
                    is_resolved=False,
                    created_at=datetime.now(timezone.utc),
                ),
                Alert(
                    zone_id="ZONE_02",
                    alert_type="air_quality",
                    severity="warning",
                    title="PM2.5 threshold breach — Koramangala",
                    message="PM2.5 reading: 162 µg/m³ (threshold: 150). Advisory in effect.",
                    recommended_actions=["Issue public health advisory", "Restrict heavy vehicles"],
                    triggered_by="sensor_threshold",
                    is_acknowledged=False,
                    is_resolved=False,
                    created_at=datetime.now(timezone.utc),
                ),
                Alert(
                    zone_id="ZONE_05",
                    alert_type="incident_escalation",
                    severity="high",
                    title="Multi-vehicle accident — MG Road",
                    message="3-vehicle collision reported. Lane blockage confirmed by TomTom.",
                    recommended_actions=["Dispatch ambulance", "Close affected lane", "Reroute traffic"],
                    triggered_by="tomtom_incidents",
                    is_acknowledged=False,
                    is_resolved=False,
                    created_at=datetime.now(timezone.utc),
                ),
            ]
            for a in demo_alerts:
                await a.insert()
            alerts = demo_alerts
            logger.info("Seeded 3 demo alerts into MongoDB")

        return AlertListResponse(
            total=len(alerts),
            alerts=[
                AlertResponse(
                    alert_id=a.alert_id,
                    zone_id=a.zone_id,
                    alert_type=a.alert_type,
                    severity=a.severity,
                    title=a.title,
                    message=a.message,
                    recommended_actions=a.recommended_actions,
                    triggered_by=a.triggered_by,
                    is_acknowledged=a.is_acknowledged,
                    acknowledged_by=a.acknowledged_by,
                    acknowledged_at=a.acknowledged_at,
                    is_resolved=a.is_resolved,
                    created_at=a.created_at,
                )
                for a in alerts
            ],
        )

    except Exception as e:
        logger.error(f"Failed to list alerts from MongoDB: {e}")
        # Return empty list if MongoDB is down — don't crash the endpoint
        return AlertListResponse(total=0, alerts=[])


@router.post(
    "",
    response_model=AlertResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a manual alert (Planner+)",
)
async def create_alert(
    alert_data: AlertCreate,
    current_user: User = Depends(require_planner),
) -> AlertResponse:
    """
    Create a manual alert.

    The alert is saved to MongoDB and broadcast to all
    connected WebSocket clients immediately.
    """
    try:
        from app.models.mongo.alert import Alert

        alert = Alert(
            zone_id=alert_data.zone_id,
            alert_type=alert_data.alert_type,
            severity=alert_data.severity,
            title=alert_data.title,
            message=alert_data.message,
            recommended_actions=alert_data.recommended_actions,
            triggered_by=alert_data.triggered_by,
            created_at=datetime.now(timezone.utc),
        )
        await alert.insert()

        # Broadcast to WebSocket clients
        ws_message = {
            "event": "alert_created",
            "payload": {
                "alert_id": alert.alert_id,
                "zone_id": alert.zone_id,
                "alert_type": alert.alert_type,
                "severity": alert.severity,
                "title": alert.title,
                "message": alert.message,
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        await manager.broadcast(ws_message, zone_id=alert.zone_id)

        logger.info(
            f"Alert created: {alert.alert_type} "
            f"(severity={alert.severity}) by {current_user.email}"
        )

        return AlertResponse(
            alert_id=alert.alert_id,
            zone_id=alert.zone_id,
            alert_type=alert.alert_type,
            severity=alert.severity,
            title=alert.title,
            message=alert.message,
            recommended_actions=alert.recommended_actions,
            triggered_by=alert.triggered_by,
            is_acknowledged=alert.is_acknowledged,
            acknowledged_by=alert.acknowledged_by,
            acknowledged_at=alert.acknowledged_at,
            is_resolved=alert.is_resolved,
            created_at=alert.created_at,
        )

    except Exception as e:
        logger.error(f"Failed to create alert: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create alert: {str(e)}",
        )


@router.post("/{alert_id}/acknowledge", response_model=dict)
async def acknowledge_alert(
    alert_id: str,
    ack_data: AlertAcknowledge,
    _: User = Depends(get_current_active_user),
) -> dict:
    """Acknowledge an alert to mark it as seen."""
    try:
        from app.models.mongo.alert import Alert

        alert = await Alert.find_one(Alert.alert_id == alert_id)
        if alert is None:
            raise HTTPException(status_code=404, detail="Alert not found")

        alert.is_acknowledged = True
        alert.acknowledged_by = ack_data.acknowledged_by
        alert.acknowledged_at = datetime.now(timezone.utc)
        await alert.save()

        return {"success": True, "message": "Alert acknowledged"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── WebSocket Endpoint ────────────────────────────────────────────────────────

@router.websocket("/ws")
async def alerts_websocket(
    websocket: WebSocket,
    token: Optional[str] = Query(None, description="JWT access token"),
) -> None:
    """
    WebSocket endpoint for real-time alert streaming.

    Connect: ws://localhost:8000/api/v1/alerts/ws?token=<access_token>

    After connecting, optionally subscribe to a zone:
        Send: {"event": "subscribe", "zone_id": "ZONE_01"}

    Receive alerts as JSON:
        {"event": "alert_created", "payload": {...}, "timestamp": "..."}
    """
    # Authenticate via query param token
    if token is None:
        await websocket.close(code=4001, reason="Token required")
        return

    payload = decode_access_token(token)
    if payload is None:
        await websocket.close(code=4001, reason="Invalid or expired token")
        return

    user_id = payload.get("sub")
    role = payload.get("role", "viewer")

    zone_filter = None  # start with no zone filter

    await manager.connect(websocket, zone_filter=zone_filter)

    # Send welcome message
    await manager.send_to_one(websocket, {
        "event": "connected",
        "payload": {
            "message": "Connected to NeuroCity real-time alert stream",
            "user_id": user_id,
            "role": role,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })

    try:
        while True:
            # Wait for messages from client
            raw_data = await websocket.receive_text()

            try:
                client_message = json.loads(raw_data)
                event = client_message.get("event")

                if event == "subscribe":
                    # Client wants alerts for a specific zone
                    new_zone_id = client_message.get("zone_id")
                    manager.disconnect(websocket)
                    zone_filter = new_zone_id
                    await manager.connect(websocket, zone_filter=zone_filter)

                    await manager.send_to_one(websocket, {
                        "event": "subscribed",
                        "payload": {"zone_id": zone_filter},
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    })

                elif event == "unsubscribe":
                    # Client wants all alerts again
                    manager.disconnect(websocket)
                    zone_filter = None
                    await manager.connect(websocket, zone_filter=None)

                elif event == "ping":
                    # Keep-alive ping
                    await manager.send_to_one(websocket, {
                        "event": "pong",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    })

            except json.JSONDecodeError:
                pass  # Ignore malformed messages

    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info(f"WebSocket client disconnected (user: {user_id})")