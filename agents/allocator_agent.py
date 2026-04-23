"""Resource Allocator Agent — Maximizes system efficiency through priority-weighted allocation."""

from __future__ import annotations
import logging
from typing import TYPE_CHECKING
from .base_agent import BaseAgent

if TYPE_CHECKING:
    from core.models import SimulationState

logger = logging.getLogger(__name__)


class AllocatorAgent(BaseAgent):
    agent_id = "resource_allocator"
    agent_type = "allocator"
    role = "allocator"
    priority = "high"
    personality = "balanced"

    async def propose_allocation(
        self,
        state: "SimulationState",
        tick: int,
        requests: list[dict],
        budget_result: dict,
        sla_result: dict,
    ) -> dict:
        ctx = await self._build_context(
            state, tick,
            payload={
                "requests": requests,
                "budget_verdict": budget_result.get("verdict", "WITHIN_BUDGET"),
                "budget_cut_percent": budget_result.get("recommended_cut_percent", 0),
                "sla_override_cost": sla_result.get("override_cost_for_critical", False),
                "at_risk_services": sla_result.get("at_risk_services", []),
            },
            skill_name="allocation_proposal",
        )
        result = await self.registry.execute("allocation_proposal", ctx)
        if result.success:
            logger.info(
                f"Allocation proposed — "
                f"efficiency {result.output.get('overall_efficiency_pct', 0):.1f}%"
            )
            return result.output
        # Fallback: equal split
        equal_cpu = state.resource_pool.cpu_available // max(len(requests), 1)
        return {
            "allocations": {
                r["agent_id"]: {"cpu": equal_cpu, "gpu": 0, "memory_gb": 64, "satisfaction_pct": 70}
                for r in requests
            },
            "overall_efficiency_pct": 70.0,
        }
