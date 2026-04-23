"""
Memory Manager — Provides short-term and long-term memory for all agents.

Short-term memory: in-process dict (current simulation state, per-tick data)
Long-term memory:  SQLite via aiosqlite or DynamoDB via boto3
"""

from __future__ import annotations

import json
import logging
import time
import asyncio
from collections import defaultdict
from typing import Any, Optional

try:
    import aiosqlite
except ImportError:
    aiosqlite = None
import boto3
from core.config import config

logger = logging.getLogger(__name__)

DB_PATH = "./archon_memory.db"


class MemoryManager:
    """
    Dual-layer memory for all ARCHON agents.

    Short-term  — per-tick context (lost on process restart)
    Long-term   — SQLite or DynamoDB decisions and events (persists across runs)
    """

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._short_term: dict[str, list[dict]] = defaultdict(list)
        self._initialized = False
        self.use_dynamo = bool(config.dynamodb_table)
        self.dynamo = None
        if self.use_dynamo:
            self.dynamo = boto3.resource("dynamodb")
            self.table = self.dynamo.Table(config.dynamodb_table)

    async def initialize(self) -> None:
        """Create database tables if they don't exist (SQLite only)."""
        if self.use_dynamo:
            self._initialized = True
            logger.info(f"Memory Manager initialized (DynamoDB: {config.dynamodb_table})")
            return

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS agent_decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    satisfaction_pct REAL,
                    strategy TEXT,
                    bid_multiplier REAL,
                    data TEXT,
                    created_at REAL DEFAULT (strftime('%s','now'))
                )
            """)
            await db.execute("""
                CREATE TABLE IF NOT EXISTS agent_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_id TEXT NOT NULL,
                    tick INTEGER NOT NULL,
                    event_type TEXT,
                    data TEXT,
                    created_at REAL DEFAULT (strftime('%s','now'))
                )
            """)
            await db.execute("CREATE INDEX IF NOT EXISTS idx_agent_decisions ON agent_decisions(agent_id)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_agent_events ON agent_events(agent_id)")
            await db.commit()
        self._initialized = True
        logger.info("Memory Manager initialized (SQLite)")

    # ── Short-term memory ────────────────────────────────────────────────────

    def store_short_term(self, agent_id: str, key: str, value: Any) -> None:
        self._short_term[agent_id].append({"key": key, "value": value, "ts": time.time()})
        if len(self._short_term[agent_id]) > 20:
            self._short_term[agent_id] = self._short_term[agent_id][-20:]

    def get_short_term(self, agent_id: str, key: Optional[str] = None) -> list[dict]:
        entries = self._short_term.get(agent_id, [])
        if key:
            return [e for e in entries if e.get("key") == key]
        return entries

    # ── Long-term memory ─────────────────────────────────────────────────────

    async def store_decision(self, agent_id: str, decision: dict) -> None:
        if not self._initialized:
            return
        
        if self.use_dynamo:
            item = {
                "agent_id": agent_id,
                "tick": int(decision.get("tick", 0)),
                "type": "decision",
                "satisfaction_pct": str(decision.get("satisfaction_pct", 0.0)),
                "strategy": decision.get("strategy", ""),
                "bid_multiplier": str(decision.get("bid_multiplier", 1.0)),
                "data": json.dumps(decision),
                "created_at": int(time.time())
            }
            await asyncio.to_thread(self.table.put_item, Item=item)
            return

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """INSERT INTO agent_decisions
                   (agent_id, tick, satisfaction_pct, strategy, bid_multiplier, data)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    agent_id,
                    decision.get("tick", 0),
                    decision.get("satisfaction_pct", 0.0),
                    decision.get("strategy", ""),
                    decision.get("bid_multiplier", 1.0),
                    json.dumps(decision),
                ),
            )
            await db.commit()

    async def store_event(self, agent_id: str, event: dict) -> None:
        if not self._initialized:
            return

        if self.use_dynamo:
            item = {
                "agent_id": agent_id,
                "tick": int(event.get("tick", 0)),
                "type": f"event_{event.get('event', 'unknown')}",
                "event_type": event.get("event", "unknown"),
                "data": json.dumps(event.get("data", {})),
                "created_at": int(time.time())
            }
            await asyncio.to_thread(self.table.put_item, Item=item)
            return

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """INSERT INTO agent_events (agent_id, tick, event_type, data)
                   VALUES (?, ?, ?, ?)""",
                (
                    agent_id,
                    event.get("tick", 0),
                    event.get("event", "unknown"),
                    json.dumps(event.get("data", {})),
                ),
            )
            await db.commit()

    async def get_recent(self, agent_id: str, limit: int = 5) -> list[dict]:
        """Retrieve recent decisions for an agent."""
        if not self._initialized:
            return []

        if self.use_dynamo:
            from boto3.dynamodb.conditions import Key
            response = await asyncio.to_thread(
                self.table.query,
                KeyConditionExpression=Key("agent_id").eq(agent_id),
                ScanIndexForward=False,
                Limit=limit * 2
            )
            items = response.get("Items", [])
            decisions = [i for i in items if i.get("type") == "decision"][:limit]
            return [
                {
                    "tick": int(i["tick"]),
                    "satisfaction_pct": float(i["satisfaction_pct"]),
                    "strategy": i["strategy"],
                    "bid_multiplier": float(i["bid_multiplier"]),
                    "data": json.loads(i["data"]) if i.get("data") else {},
                }
                for i in decisions
            ]

        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                """SELECT tick, satisfaction_pct, strategy, bid_multiplier, data
                   FROM agent_decisions
                   WHERE agent_id = ?
                   ORDER BY tick DESC
                   LIMIT ?""",
                (agent_id, limit),
            ) as cursor:
                rows = await cursor.fetchall()
                return [
                    {
                        "tick": row[0],
                        "satisfaction_pct": row[1],
                        "strategy": row[2],
                        "bid_multiplier": row[3],
                        "data": json.loads(row[4]) if row[4] else {},
                    }
                    for row in rows
                ]

    async def get_all_decisions(self, agent_id: str) -> list[dict]:
        if self.use_dynamo:
            from boto3.dynamodb.conditions import Key
            response = await asyncio.to_thread(
                self.table.query,
                KeyConditionExpression=Key("agent_id").eq(agent_id),
                ScanIndexForward=True
            )
            items = response.get("Items", [])
            return [
                {
                    "tick": int(i["tick"]),
                    "satisfaction_pct": float(i.get("satisfaction_pct", 0)),
                    "strategy": i.get("strategy", "")
                }
                for i in items if i.get("type") == "decision"
            ]

        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT tick, satisfaction_pct, strategy FROM agent_decisions WHERE agent_id = ? ORDER BY tick",
                (agent_id,),
            ) as cursor:
                rows = await cursor.fetchall()
                return [{"tick": r[0], "satisfaction_pct": r[1], "strategy": r[2]} for r in rows]

    async def clear_all(self) -> None:
        if self.use_dynamo:
            return

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("DELETE FROM agent_decisions")
            await db.execute("DELETE FROM agent_events")
            await db.commit()
        self._short_term.clear()
        logger.info("Memory cleared")
