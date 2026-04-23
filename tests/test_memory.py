"""
Tests for the Memory Manager — short-term and long-term memory.
"""

import pytest


@pytest.mark.asyncio
class TestMemoryManager:
    async def test_initialize_creates_tables(self, memory_manager):
        assert memory_manager._initialized is True

    async def test_store_and_retrieve_decision(self, memory_manager):
        decision = {
            "tick": 5,
            "satisfaction_pct": 82.5,
            "strategy": "MAINTAIN",
            "bid_multiplier": 1.0,
        }
        await memory_manager.store_decision("fraud_detection", decision)
        records = await memory_manager.get_recent("fraud_detection", limit=5)
        assert len(records) >= 1
        assert records[0]["satisfaction_pct"] == pytest.approx(82.5)

    async def test_get_recent_respects_limit(self, memory_manager):
        for tick in range(10):
            await memory_manager.store_decision("analytics", {
                "tick": tick, "satisfaction_pct": 70 + tick,
                "strategy": "MAINTAIN", "bid_multiplier": 1.0,
            })
        records = await memory_manager.get_recent("analytics", limit=3)
        assert len(records) == 3

    async def test_get_recent_returns_latest_first(self, memory_manager):
        for tick in range(5):
            await memory_manager.store_decision("payments_api", {
                "tick": tick, "satisfaction_pct": float(tick * 10),
                "strategy": "MAINTAIN", "bid_multiplier": 1.0,
            })
        records = await memory_manager.get_recent("payments_api", limit=5)
        # Should be most recent first
        ticks = [r["tick"] for r in records]
        assert ticks == sorted(ticks, reverse=True)

    async def test_store_and_retrieve_event(self, memory_manager):
        await memory_manager.store_event("ml_training", {
            "tick": 3,
            "event": "resource_request",
            "data": {"cpu": 16, "gpu": 16},
        })
        # No assertion on retrieval since events don't have a dedicated get method
        # but should not raise
        assert True

    async def test_short_term_memory(self, memory_manager):
        memory_manager.store_short_term("test_agent", "last_bid", 120.5)
        entries = memory_manager.get_short_term("test_agent", "last_bid")
        assert len(entries) >= 1
        assert entries[-1]["value"] == 120.5

    async def test_clear_all(self, memory_manager):
        await memory_manager.store_decision("clear_test", {
            "tick": 1, "satisfaction_pct": 50, "strategy": "X", "bid_multiplier": 1.0,
        })
        await memory_manager.clear_all()
        records = await memory_manager.get_recent("clear_test", limit=5)
        assert len(records) == 0

    async def test_empty_memory_returns_empty_list(self, memory_manager):
        records = await memory_manager.get_recent("nonexistent_agent", limit=5)
        assert records == []

    async def test_get_all_decisions(self, memory_manager):
        for tick in range(3):
            await memory_manager.store_decision("test_agent", {
                "tick": tick, "satisfaction_pct": 75.0,
                "strategy": "MAINTAIN", "bid_multiplier": 1.0,
            })
        all_decisions = await memory_manager.get_all_decisions("test_agent")
        assert len(all_decisions) >= 3
