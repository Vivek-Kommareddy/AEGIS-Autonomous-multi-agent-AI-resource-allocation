"""
Base Agent — Abstract base class for all Aegis agents.

Each agent:
  - Has a unique identity (id, type, role, priority, personality)
  - Owns a reference to the SkillRegistry (to invoke Claude Skills)
  - Owns a reference to the MemoryManager (to read/write long-term memory)
  - Implements role-specific methods as needed
"""

from __future__ import annotations

import logging
from abc import ABC
from typing import Any, TYPE_CHECKING

from claude_skills import SkillContext, SkillRegistry

if TYPE_CHECKING:
    from memory.memory_manager import MemoryManager
    from core.models import SimulationState

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """
    Every Aegis agent extends this class.
    Agents are thin orchestrators — all reasoning goes through Claude Skills.
    """

    # Must be set by subclasses
    agent_id: str = "base_agent"
    agent_type: str = "base"
    role: str = "service"          # service | cost_controller | reliability | allocator | mediator
    priority: str = "normal"       # critical | high | normal | low
    personality: str = "balanced"  # aggressive | conservative | balanced

    def __init__(self, skill_registry: SkillRegistry, memory_manager: "MemoryManager"):
        self.registry = skill_registry
        self.memory = memory_manager
        self.bid_multiplier: float = 1.0
        self._tick_requested: dict = {}
        self._tick_allocated: dict = {}
        logger.debug(f"Agent initialized: {self.agent_id} ({self.role})")

    def reset(self) -> None:
        """Reset agent state for a new simulation run."""
        self.bid_multiplier = 1.0
        self._tick_requested = {}
        self._tick_allocated = {}

    async def _get_memory_context(self, limit: int = 5) -> list[dict]:
        """Retrieve recent memory entries for context injection."""
        return await self.memory.get_recent(self.agent_id, limit=limit)

    async def _build_context(
        self,
        state: "SimulationState",
        tick: int,
        payload: dict[str, Any],
        skill_name: str,
    ) -> SkillContext:
        """Build a SkillContext from the current simulation state."""
        memory_ctx = await self._get_memory_context()
        return SkillContext(
            agent_id=self.agent_id,
            agent_type=self.agent_type,
            agent_personality=self.personality,
            priority_tier=self.priority,
            payload=payload,
            system_state=self._extract_state_snapshot(state),
            memory_context=memory_ctx,
            tick=tick,
        )

    def _extract_state_snapshot(self, state: "SimulationState") -> dict:
        """Extract a lean state snapshot for Claude context."""
        pool = state.resource_pool
        return {
            "tick": state.tick,
            "budget_total": state.budget_total,
            "budget_remaining": state.budget_remaining,
            "budget_spent_total": state.budget_spent_total,
            "total_cpu": pool.total_cpu,
            "total_gpu": pool.total_gpu,
            "total_memory_gb": pool.total_memory_gb,
            "cpu_available": pool.cpu_available,
            "gpu_available": pool.gpu_available,
            "memory_available_gb": pool.memory_available_gb,
            "overall_efficiency_pct": state.overall_efficiency_pct,
            "total_sla_breaches": state.total_sla_breaches,
        }
