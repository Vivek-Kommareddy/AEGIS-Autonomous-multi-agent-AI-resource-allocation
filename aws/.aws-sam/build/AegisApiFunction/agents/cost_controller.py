"""Cost Controller Agent — Minimizes spend while protecting critical services."""

from __future__ import annotations
import logging
from typing import TYPE_CHECKING
from .base_agent import BaseAgent

if TYPE_CHECKING:
    from core.models import SimulationState

logger = logging.getLogger(__name__)


class CostControllerAgent(BaseAgent):
    agent_id = "cost_controller"
    agent_type = "cost_controller"
    role = "cost_controller"
    priority = "high"
    personality = "conservative"

    async def analyze_budget(
        self,
        state: "SimulationState",
        tick: int,
        requests: list[dict],
        total_requested_cost: float,
    ) -> dict:
        summary = [
            {"agent": r.get("agent_id"), "cost": r.get("bid_price", 0), "priority": r.get("priority")}
            for r in requests
        ]
        ctx = await self._build_context(
            state, tick,
            payload={
                "requests_summary": summary,
                "total_requested_cost": total_requested_cost,
            },
            skill_name="budget_analysis",
        )
        result = await self.registry.execute("budget_analysis", ctx)
        if result.success:
            logger.info(f"Budget verdict: {result.output.get('verdict')} — "
                        f"${total_requested_cost:.0f} requested, "
                        f"${state.budget_remaining:.0f} remaining")
            return result.output
        return {"verdict": "WITHIN_BUDGET", "recommended_cut_percent": 0, "confidence": 0.5}
