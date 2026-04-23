"""
Communication Layer — Event-driven message passing between agents.

All inter-agent communication goes through this layer.
Messages are typed, timestamped, and stored for the negotiation feed on the dashboard.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import defaultdict
from typing import Callable, Awaitable

from .models import NegotiationMessage

logger = logging.getLogger(__name__)

MessageHandler = Callable[[NegotiationMessage], Awaitable[None]]


class CommunicationLayer:
    """
    Pub/sub message bus for ARCHON agents.

    Agents can publish messages and subscribe to message types.
    The communication layer also maintains a log of all messages
    for the simulation feed and post-hoc analysis.
    """

    def __init__(self):
        self._subscriptions: dict[str, list[MessageHandler]] = defaultdict(list)
        self._message_log: list[NegotiationMessage] = []
        self._lock = asyncio.Lock()

    async def publish(self, message: NegotiationMessage) -> None:
        """Publish a message and notify all subscribers for its type."""
        async with self._lock:
            self._message_log.append(message)

        handlers = self._subscriptions.get(message.message_type, [])
        handlers += self._subscriptions.get("*", [])   # wildcard subscribers

        await asyncio.gather(*[h(message) for h in handlers], return_exceptions=True)
        logger.debug(f"[{message.message_type}] {message.agent_id}: {message.content[:60]}")

    def subscribe(self, message_type: str, handler: MessageHandler) -> None:
        """Subscribe to a message type. Use '*' for all messages."""
        self._subscriptions[message_type].append(handler)

    async def broadcast_event(
        self,
        tick: int,
        agent_id: str,
        event_type: str,
        content: str,
        data: dict | None = None,
    ) -> None:
        """Helper to publish a pre-formatted event message."""
        msg = NegotiationMessage(
            tick=tick,
            agent_id=agent_id,
            message_type=event_type,
            content=content,
            data=data or {},
            timestamp=time.time(),
        )
        await self.publish(msg)

    def get_recent_messages(self, limit: int = 50) -> list[dict]:
        """Return the most recent messages for dashboard display."""
        recent = self._message_log[-limit:]
        return [
            {
                "tick": m.tick,
                "agent_id": m.agent_id,
                "type": m.message_type,
                "content": m.content,
                "timestamp": m.timestamp,
            }
            for m in recent
        ]

    def get_messages_for_tick(self, tick: int) -> list[NegotiationMessage]:
        return [m for m in self._message_log if m.tick == tick]

    def clear(self) -> None:
        self._message_log.clear()
        logger.debug("Communication layer cleared")
