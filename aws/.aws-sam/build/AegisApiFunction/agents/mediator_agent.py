"""Mediator Agent — Renders final, binding resource allocation decisions."""

from __future__ import annotations
import logging
from typing import TYPE_CHECKING
from .base_agent import BaseAgent

if TYPE_CHECKING:
    from core.models import SimulationState

logger = logging.getLogger(__name__)


class MediatorAgent(BaseAgent):
    agent_id = "mediator"
    agent_type = "mediator"
    role = "mediator"
    priority = "critical"
    personality = "balanced"

    async def mediate(
        self,
        state: "SimulationState",
        tick: int,
        allocation_proposal: dict,
        negotiations: list[dict],
        sla_flags: list[dict],
        budget_verdict: str,
        original_requests: list[dict],
    ) -> dict:
        # Build a lookup of original requests by agent_id
        orig_lookup = {
            r.get("agent_id"): r.get("resource_request", {})
            for r in original_requests
        }
        ctx = await self._build_context(
            state, tick,
            payload={
                "allocation_proposal": allocation_proposal.get("allocations", {}),
                "negotiations": negotiations,
                "sla_flags": sla_flags,
                "budget_verdict": budget_verdict,
                "original_requests": orig_lookup,
            },
            skill_name="mediation_decision",
        )
        result = await self.registry.execute("mediation_decision", ctx)
        if result.success:
            final = result.output
            logger.info(
                f"Mediation complete — "
                f"satisfaction {final.get('overall_satisfaction_pct', 0):.1f}%, "
                f"{len(final.get('disputes_resolved', []))} disputes resolved"
            )
            return final
        # Fallback: pass through proposal unchanged
        return {
            "final_allocations": allocation_proposal.get("allocations", {}),
            "disputes_resolved": [],
            "overrides_applied": [],
            "is_binding": True,
            "overall_satisfaction_pct": 70.0,
        }
