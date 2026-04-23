"""
WebSocket Manager — Broadcasts real-time simulation state to all connected dashboard clients.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Maintains a list of active WebSocket connections and broadcasts state updates."""

    def __init__(self):
        self._connections: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.append(ws)
        logger.info(f"WebSocket client connected ({len(self._connections)} total)")

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self._connections:
            self._connections.remove(ws)
        logger.info(f"WebSocket client disconnected ({len(self._connections)} remaining)")

    async def broadcast(self, data: Any) -> None:
        """Broadcast a message to all connected clients."""
        if not self._connections:
            return
        message = json.dumps(data) if not isinstance(data, str) else data
        dead = []
        for ws in self._connections:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    @property
    def connection_count(self) -> int:
        return len(self._connections)
