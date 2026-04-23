"""
Sustainability Agent — Carbon-aware resource allocation for ESG compliance.

Tracks Scope 2 emissions per service per tick, recommends green windows,
and generates board-level ESG reporting data.

In 2026, Fortune 500 companies have board-level carbon commitments.
This agent ensures the resource economy is net-zero aware.
"""

from __future__ import annotations
import logging
from typing import TYPE_CHECKING

from .base_agent import BaseAgent

if TYPE_CHECKING:
    from core.models import SimulationState

logger = logging.getLogger(__name__)


class SustainabilityAgent(BaseAgent):
    agent_id = "sustainability"
    agent_type = "sustainability"
    role = "sustainability"
    priority = "normal"
    personality = "conservative"

    def __init__(self, skill_registry, memory_manager):
        super().__init__(skill_registry, memory_manager)
        self.total_co2e_grams: float = 0.0
        self.esg_history: list[dict] = []
        self.cloud_region: str = "us-east-1"

    async def assess_carbon(
        self,
        state: "SimulationState",
        tick: int,
        final_allocations: dict,
    ) -> dict:
        """Compute carbon footprint of this tick's allocation and recommend greener alternatives."""
        ctx = await self._build_context(
            state, tick,
            payload={
                "allocations": final_allocations,
                "cloud_region": self.cloud_region,
            },
            skill_name="carbon_optimization",
        )
        result = await self.registry.execute("carbon_optimization", ctx)

        if result.success:
            co2e = result.output.get("co2e_grams_per_tick", 0)
            self.total_co2e_grams += co2e
            entry = {
                "tick": tick,
                "co2e_grams": co2e,
                "esg_rating": result.output.get("esg_rating", "C"),
                "carbon_score": result.output.get("carbon_score", 50),
                "green_savings_pct": result.output.get("green_savings_pct", 0),
                "recommendation": result.output.get("recommendation", ""),
            }
            self.esg_history.append(entry)
            logger.info(
                f"[Sustainability] Tick {tick}: {co2e:.1f}g CO2e, "
                f"ESG={entry['esg_rating']}, "
                f"total={self.total_co2e_grams:.0f}g"
            )
            return result.output
        return {"co2e_grams_per_tick": 0, "esg_rating": "C", "recommendation": ""}

    @property
    def esg_summary(self) -> dict:
        ratings = [e["esg_rating"] for e in self.esg_history]
        return {
            "total_co2e_grams": round(self.total_co2e_grams, 1),
            "total_co2e_kg": round(self.total_co2e_grams / 1000, 3),
            "avg_esg_rating": ratings[-1] if ratings else "N/A",
            "ticks_assessed": len(self.esg_history),
            "latest": self.esg_history[-1] if self.esg_history else {},
        }
