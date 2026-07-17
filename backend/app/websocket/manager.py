import json
from typing import Dict
from fastapi import WebSocket


class ConnectionManager:
    """
    Tracks active WebSocket connections keyed by internal user id.
    Single-process in-memory implementation - fine for Termux/dev and
    small-to-medium deployments. For multi-instance production scaling,
    back this with Redis pub/sub (REDIS_URL is already in config).
    """

    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, user_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[user_id] = websocket

    def disconnect(self, user_id: str):
        self.active_connections.pop(user_id, None)

    def is_online(self, user_id: str) -> bool:
        return user_id in self.active_connections

    async def send_to_user(self, user_id: str, payload: dict):
        ws = self.active_connections.get(user_id)
        if ws:
            await ws.send_text(json.dumps(payload))

    async def broadcast_presence(self, user_id: str, online: bool):
        payload = {"type": "presence", "user_id": user_id, "online": online}
        for ws in list(self.active_connections.values()):
            await ws.send_text(json.dumps(payload))


manager = ConnectionManager()
