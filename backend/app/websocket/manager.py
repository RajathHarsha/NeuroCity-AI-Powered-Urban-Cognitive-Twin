from fastapi import WebSocket
from typing import Dict, List
import asyncio

class ConnectionManager:
    def __init__(self):
        self.active: Dict[str, List[WebSocket]] = {
            "alerts": [], "traffic": [], "incidents": []
        }

    async def connect(self, ws: WebSocket, channel: str):
        await ws.accept()
        self.active.setdefault(channel, []).append(ws)

    def disconnect(self, ws: WebSocket, channel: str):
        try: self.active[channel].remove(ws)
        except: pass

    async def broadcast(self, message: dict, channel: str):
        dead = []
        for ws in self.active.get(channel, []):
            try: await ws.send_json(message)
            except: dead.append(ws)
        for ws in dead: self.disconnect(ws, channel)

manager = ConnectionManager()