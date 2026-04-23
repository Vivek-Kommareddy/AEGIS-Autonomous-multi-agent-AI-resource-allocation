"""Reliability Agent — Protects SLA obligations. Can override budget decisions."""

from __future__ import annotations
import logging
from typing import TYPE_CHECKING
from .base_agent import BaseAgent

if TYPE_CHECKING:
    from core.models import SimulationState

logger = logging.getLogger(__name__)


class ReliabilityAgent(BaseAgent):
    agent_id = "reliability_agent"
    agent_type = "reliability"
    role = "reliability"
    priority = "critical"
    personality = "aggressive"   # Will push hard for critical services

    async def assess_sla(
        self,
        state: "SimulationState",
        tick: int,
        requests: list[dict],
    ) -> dict:
        # Enrich requests with estimated allocation percentage
        enriched_requests = []
        pool = state.resource_pool
        for req in requests:
            cpu_ask = req.get("resource_request", {}).get("cpu", 0)
            # Rough estimate: assume proportional to pool size
            allocated_pct = min(100.0, (pool.cpu_available / max(pool.total_cpu, 1)) * 100)
            enriched_requests.append({
                **req,
                "allocated_pct": allocated_pct,
            })

        ctx = await self._build_context(
            state, tick,
            payload={"requests": enriched_requests},
            skill_name="sla_assessment",
        )
        result = await self.registry.execute("sla_assessment", ctx)
        if result.success:
            at_risk = result.output.get("at_risk_services", [])
            if at_risk:
                logger.warning(f"SLA Assessment: {len(at_risk)} service(s) at risk")
            return result.output
        return {"at_risk_services": [], "protected_services": [], "override_cost_for_critical": False}
