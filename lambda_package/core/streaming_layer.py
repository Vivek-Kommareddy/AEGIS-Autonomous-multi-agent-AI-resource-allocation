"""
Streaming Layer — Kafka-style async event bus for ARCHON.

Decouples producers from consumers with typed, partitioned event streams.
Each event type is a separate "topic" with ordered delivery guarantees.

Topics:
  resource.requests     — agent resource bid events
  allocation.proposals  — allocator proposals
  negotiations          — counter-proposals and decisions
  compliance.events     — SOC2/PCI-DSS attestations
  anomalies             — red team findings
  carbon.metrics        — ESG emissions data
  multicloud.decisions  — cloud placement arbitrage
  twin.predictions      — digital twin forecasts
  system.alerts         — high-priority cross-cutting alerts

In production: replace with Apache Kafka, AWS Kinesis, or Azure Event Hubs.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Callable, Awaitable, Optional

logger = logging.getLogger(__name__)

# Topic names
class Topics:
    RESOURCE_REQUESTS    = "resource.requests"
    ALLOCATION_PROPOSALS = "allocation.proposals"
    NEGOTIATIONS         = "negotiations"
    COMPLIANCE_EVENTS    = "compliance.events"
    ANOMALIES            = "anomalies"
    CARBON_METRICS       = "carbon.metrics"
    MULTICLOUD_DECISIONS = "multicloud.decisions"
    TWIN_PREDICTIONS     = "twin.predictions"
    SYSTEM_ALERTS        = "system.alerts"
    COALITION_EVENTS     = "coalition.events"


@dataclass
class StreamEvent:
    topic: str
    key: str                  # partition key (e.g. agent_id)
    payload: dict[str, Any]
    tick: int
    timestamp: float = field(default_factory=time.time)
    event_id: str = ""

    def __post_init__(self):
        if not self.event_id:
            self.event_id = f"{self.topic}:{self.key}:{self.tick}:{int(self.timestamp * 1000) % 10000}"


StreamConsumer = Callable[[StreamEvent], Awaitable[None]]


class StreamPartition:
    """A single ordered partition of a topic."""
    def __init__(self, max_size: int = 500):
        self._queue: deque[StreamEvent] = deque(maxlen=max_size)
        self._consumers: list[StreamConsumer] = []
        self._processed: int = 0

    def add_consumer(self, consumer: StreamConsumer) -> None:
        self._consumers.append(consumer)

    async def publish(self, event: StreamEvent) -> None:
        self._queue.append(event)
        await asyncio.gather(*[c(event) for c in self._consumers], return_exceptions=True)
        self._processed += 1

    def get_recent(self, n: int = 20) -> list[StreamEvent]:
        return list(self._queue)[-n:]

    @property
    def lag(self) -> int:
        return len(self._queue)


class ARCHONStreamBus:
    """
    Multi-topic, partitioned async event streaming bus.

    Usage:
        bus = ARCHONStreamBus()
        bus.subscribe(Topics.ANOMALIES, my_alert_handler)

        await bus.publish(Topics.RESOURCE_REQUESTS, agent_id, {
            "cpu": 12, "bid_price": 120
        }, tick=5)
    """

    def __init__(self, partitions_per_topic: int = 3):
        self._partitions: dict[str, list[StreamPartition]] = defaultdict(
            lambda: [StreamPartition() for _ in range(partitions_per_topic)]
        )
        self._partitions_per_topic = partitions_per_topic
        self._global_log: deque[StreamEvent] = deque(maxlen=1000)
        self._metrics: dict[str, int] = defaultdict(int)

    def _get_partition(self, topic: str, key: str) -> StreamPartition:
        """Consistent hashing to select partition by key."""
        idx = hash(key) % self._partitions_per_topic
        return self._partitions[topic][idx]

    def subscribe(self, topic: str, consumer: StreamConsumer) -> None:
        """Subscribe to all partitions of a topic."""
        for partition in self._partitions[topic]:
            partition.add_consumer(consumer)
        logger.debug(f"[Stream] Subscribed to {topic}")

    async def publish(
        self,
        topic: str,
        key: str,
        payload: dict[str, Any],
        tick: int,
    ) -> StreamEvent:
        """Publish an event to the appropriate partition."""
        event = StreamEvent(topic=topic, key=key, payload=payload, tick=tick)
        partition = self._get_partition(topic, key)
        await partition.publish(event)
        self._global_log.append(event)
        self._metrics[topic] += 1
        return event

    async def publish_alert(self, message: str, severity: str, tick: int, source: str = "system") -> None:
        """Convenience method for system alerts."""
        await self.publish(Topics.SYSTEM_ALERTS, source, {
            "message": message,
            "severity": severity,
            "source": source,
        }, tick=tick)

    def get_recent_events(self, topic: Optional[str] = None, limit: int = 50) -> list[dict]:
        """Get recent events, optionally filtered by topic."""
        events = list(self._global_log)
        if topic:
            events = [e for e in events if e.topic == topic]
        return [
            {
                "topic": e.topic,
                "key": e.key,
                "tick": e.tick,
                "timestamp": e.timestamp,
                "payload": e.payload,
                "event_id": e.event_id,
            }
            for e in events[-limit:]
        ]

    def get_metrics(self) -> dict:
        return {
            "events_per_topic": dict(self._metrics),
            "total_events": sum(self._metrics.values()),
            "topics": list(self._partitions.keys()),
            "partitions_per_topic": self._partitions_per_topic,
        }

    def get_topic_lag(self) -> dict[str, int]:
        return {
            topic: sum(p.lag for p in partitions)
            for topic, partitions in self._partitions.items()
        }
