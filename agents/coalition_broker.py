"""
Coalition Broker Agent — Cooperative game theory for resource pooling.

Evaluates agent coalitions using Shapley value analysis.
When individual agents are under-allocated, this broker negotiates
resource-sharing agreements that benefit all coalition members.

Real-world analogy: Enterprise teams pooling their cloud budgets
to get volume discounts and reserved-instance pricing.
"""

from __future__ import annotations
import logging
from typing import TYPE_CHECKING

from .base_agent import BaseAgent

if TYPE_CHECKING:
    from core.models import SimulationState

logger = logging.getLogger(__name__)


class CoalitionBrokerAgent(BaseAgent):
    agent_id = "coalition_broker"
    agent_type = "coalition_broker"
    role = "coalition_broker"
    priority = "high"
    personality = "balanced"

    def __init__(self, skill_registry, memory_manager):
        super().__init__(skill_registry, memory_manager)
        self.active_coalitions: dict[str, dict] = {}  # coalition_id -> details
        self.coalition_history: list[dict] = []

    async def evaluate_coalitions(
        self,
        state: "SimulationState",
        tick: int,
        agent_satisfactions: dict[str, float],
    ) -> dict:
        """
        Look for under-satisfied agents and propose coalitions.
        Returns proposed coalition structure if found.
        """
        # Find under-satisfied agents (< 80%)
        under_satisfied = {
            agent_id: sat
            for agent_id, sat in agent_satisfactions.items()
            if sat < 80.0 and agent_id in ("analytics", "ml_training")
        }

        if len(under_satisfied) < 2:
            return {"coalition_proposed": False, "reason": "Insufficient under-satisfied agents"}

        agent_ids = list(under_satisfied.keys())
        ctx = await self._build_context(
            state, tick,
            payload={
                "potential_partners": agent_ids,
                "own_allocation_pct": sum(under_satisfied.values()) / len(under_satisfied),
                "satisfactions": under_satisfied,
            },
            skill_name="coalition_formation",
        )
        # Evaluate from perspective of the most under-satisfied agent
        ctx.agent_id = min(under_satisfied, key=under_satisfied.get)

        result = await self.registry.execute("coalition_formation", ctx)

        if result.success and result.output.get("should_form_coalition"):
            coalition_id = f"C{tick:02d}"
            coalition = {
                "id": coalition_id,
                "tick_formed": tick,
                "members": result.output.get("coalition_members", agent_ids),
                "combined_request": result.output.get("combined_request", {}),
                "duration_ticks": result.output.get("duration_ticks", 3),
                "stability": result.output.get("coalition_stability", "STABLE"),
                "shapley_values": result.output.get("shapley_values", {}),
                "benefit_pct": result.output.get("coalition_benefit_pct", 0),
            }
            self.active_coalitions[coalition_id] = coalition
            self.coalition_history.append(coalition)

            logger.info(
                f"[CoalitionBroker] 🤝 Coalition {coalition_id} formed: "
                f"{coalition['members']} — benefit={coalition['benefit_pct']:.1f}%"
            )
            return {"coalition_proposed": True, "coalition": coalition, **result.output}

        return {"coalition_proposed": False, "reason": result.output.get("reasoning", "")}

    def expire_coalitions(self, current_tick: int) -> None:
        """Remove coalitions that have exceeded their duration."""
        expired = [
            cid for cid, c in self.active_coalitions.items()
            if current_tick >= c["tick_formed"] + c["duration_ticks"]
        ]
        for cid in expired:
            logger.info(f"[CoalitionBroker] Coalition {cid} expired at tick {current_tick}")
            del self.active_coalitions[cid]

    @property
    def coalition_summary(self) -> dict:
        return {
            "total_formed": len(self.coalition_history),
            "currently_active": len(self.active_coalitions),
            "active_coalitions": list(self.active_coalitions.values()),
        }
