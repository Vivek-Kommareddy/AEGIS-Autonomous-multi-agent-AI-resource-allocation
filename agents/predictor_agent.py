"""
Predictor Agent — Forward-looking resource demand forecaster.

This agent doesn't react to pressure — it PREDICTS it.
Uses the load_forecast skill with multi-turn Claude reasoning to
anticipate demand spikes 3 ticks ahead and pre-position bids.

Key capabilities:
  - Exponential moving average trend detection
  - Seasonal load pattern recognition (business hours, batch windows)
  - Anomaly-adjusted forecasts
  - Pre-bid recommendations with premium calculations
  - Digital twin integration: validates forecasts against shadow sim
"""

from __future__ import annotations
import logging
from typing import TYPE_CHECKING

from .base_agent import BaseAgent
from claude_skills.pipeline import MultiTurnSkill

if TYPE_CHECKING:
    from core.models import SimulationState

logger = logging.getLogger(__name__)


class PredictorAgent(BaseAgent):
    """
    Runs BEFORE service agents request resources.
    Issues demand forecasts that the Allocator uses for pro-active allocation.
    """
    agent_id = "predictor"
    agent_type = "predictor"
    role = "predictor"
    priority = "high"
    personality = "balanced"

    def __init__(self, skill_registry, memory_manager):
        super().__init__(skill_registry, memory_manager)
        # Multi-turn: forecast refines over 2 turns for higher confidence
        forecast_skill = skill_registry.get("load_forecast")
        self._multi_turn_forecast = MultiTurnSkill(
            forecast_skill, max_turns=2, convergence_threshold=0.88
        )

    async def forecast_all(
        self, state: "SimulationState", tick: int, agent_ids: list[str]
    ) -> dict[str, dict]:
        """
        Generate demand forecasts for all service agents.
        Returns: { agent_id: forecast_output }
        """
        forecasts = {}
        for agent_id in agent_ids:
            ctx = await self._build_context(
                state, tick,
                payload={"target_agent": agent_id, "tick": tick},
                skill_name="load_forecast",
            )
            # Override agent context to forecast for the target
            ctx.agent_id = agent_id
            ctx.agent_type = agent_id.replace("_", " ").split()[0]

            result = await self._multi_turn_forecast.run(ctx)
            forecasts[agent_id] = result.final_output
            forecasts[agent_id]["turns_used"] = result.total_turns_used
            forecasts[agent_id]["converged"] = result.converged

            logger.info(
                f"[Predictor] {agent_id}: trend={result.final_output.get('trend','?')}, "
                f"confidence={result.final_confidence:.2f}, "
                f"turns={result.total_turns_used}"
            )

        return forecasts

    async def get_pre_bid_premiums(self, forecasts: dict[str, dict]) -> dict[str, float]:
        """Extract pre-bid premium recommendations from forecasts."""
        return {
            agent_id: f.get("pre_bid_premium_pct", 0.0)
            for agent_id, f in forecasts.items()
            if f.get("pre_bid_recommendation", False)
        }
