"""
Service Agents — The four enterprise services competing for resources.

Each has a distinct personality, priority tier, and business identity:
  1. FraudDetectionAgent  — critical priority, balanced personality
  2. PaymentsAPIAgent     — high priority, aggressive personality
  3. AnalyticsAgent       — normal priority, conservative personality (can defer)
  4. MLTrainingAgent      — low priority, conservative personality (can defer)
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from .base_agent import BaseAgent

if TYPE_CHECKING:
    from core.models import SimulationState

logger = logging.getLogger(__name__)


class ServiceAgentMixin:
    """
    Shared behavior for all service agents.
    Provides: request_resources, negotiate, update_strategy.
    """

    async def request_resources(
        self, state: "SimulationState", tick: int
    ) -> dict:
        ctx = await self._build_context(
            state, tick,
            payload={"tick": tick, "current_load": 0.75},
            skill_name="resource_request",
        )
        result = await self.registry.execute("resource_request", ctx)
        if result.success:
            self._tick_requested = result.output
            await self.memory.store_event(
                self.agent_id,
                {"tick": tick, "event": "resource_request", "data": result.output}
            )
            return {
                "agent_id": self.agent_id,
                "agent_type": self.agent_type,
                "priority": self.priority,
                **result.output,
            }
        logger.error(f"{self.agent_id} resource request failed: {result.error}")
        return {"agent_id": self.agent_id, "agent_type": self.agent_type, "resource_request": {}, "bid_price": 0}

    async def negotiate(
        self,
        state: "SimulationState",
        tick: int,
        original_request: dict,
        proposed_allocation: dict,
    ) -> dict:
        ctx = await self._build_context(
            state, tick,
            payload={
                "original_request": original_request,
                "proposed_allocation": proposed_allocation,
            },
            skill_name="negotiation",
        )
        result = await self.registry.execute("negotiation", ctx)
        if result.success:
            return result.output
        return {"decision": "ACCEPT", "counter_proposal": proposed_allocation, "argument": "Accepting by default"}

    async def update_strategy(
        self,
        state: "SimulationState",
        tick: int,
        original_request: dict,
        final_allocation: dict,
    ) -> None:
        ctx = await self._build_context(
            state, tick,
            payload={
                "original_request": original_request,
                "final_allocation": final_allocation,
            },
            skill_name="strategy_update",
        )
        result = await self.registry.execute("strategy_update", ctx)
        if result.success:
            self.bid_multiplier = result.output.get("new_bid_multiplier", 1.0)
            memory_entry = result.output.get("memory_entry", {})
            if memory_entry:
                await self.memory.store_decision(self.agent_id, memory_entry)
            logger.debug(
                f"{self.agent_id} strategy updated: "
                f"{result.output.get('strategy_shift')} "
                f"(multiplier={self.bid_multiplier:.2f})"
            )


class FraudDetectionAgent(ServiceAgentMixin, BaseAgent):
    """
    Represents the real-time fraud detection system.
    Priority: CRITICAL — cannot be starved. SLA: P99 < 100ms.
    """
    agent_id = "fraud_detection"
    agent_type = "fraud_detection"
    role = "service"
    priority = "critical"
    personality = "balanced"


class PaymentsAPIAgent(ServiceAgentMixin, BaseAgent):
    """
    Represents the payments processing API.
    Priority: HIGH — must maintain TPS. SLA: 10,000 TPS.
    Personality: aggressive — will negotiate hard.
    """
    agent_id = "payments_api"
    agent_type = "payments_api"
    role = "service"
    priority = "high"
    personality = "aggressive"


class AnalyticsAgent(ServiceAgentMixin, BaseAgent):
    """
    Represents the analytics batch processing system.
    Priority: NORMAL — can defer up to 3 ticks.
    Personality: conservative — efficient, defers gracefully.
    """
    agent_id = "analytics"
    agent_type = "analytics"
    role = "service"
    priority = "normal"
    personality = "conservative"


class MLTrainingAgent(ServiceAgentMixin, BaseAgent):
    """
    Represents the ML model retraining pipeline.
    Priority: LOW — can defer up to 5 ticks.
    Personality: conservative — requests GPU, negotiates on deadline.
    """
    agent_id = "ml_training"
    agent_type = "ml_training"
    role = "service"
    priority = "low"
    personality = "conservative"
