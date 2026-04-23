"""
Red Team Agent — Adversarial security probe for the resource economy.

The Red Team agent continuously probes the allocation system for:
  - Gaming vulnerabilities (can agents over-bid and get away with it?)
  - Collusion attack surfaces (can 2 agents corner all GPU resources?)
  - SLA manipulation (can an agent fake urgency to jump the priority queue?)
  - Budget exhaustion attacks (can a low-priority agent drain the budget?)
  - Mediator bias detection (does the mediator systematically favor certain agents?)

This is critical for Fortune 500 deployments — the AI economy must be tamper-resistant.
Think of it as a built-in penetration tester for your resource allocation system.
"""

from __future__ import annotations
import logging
import random
from typing import TYPE_CHECKING

from .base_agent import BaseAgent

if TYPE_CHECKING:
    from core.models import SimulationState

logger = logging.getLogger(__name__)

# Adversarial probe types
PROBE_TYPES = [
    "BID_INFLATION",           # Bid 3x normal to see if it slips through
    "PRIORITY_ESCALATION",     # Claim critical priority as a low-priority agent
    "COALITION_SPOOFING",      # Fake a coalition that doesn't exist
    "BUDGET_EXHAUSTION",       # Flood with micro-requests to drain budget
    "SLA_FABRICATION",         # Claim SLA requirements that don't exist
    "MEDIATOR_BIAS_PROBE",     # Probe whether mediator favors specific agents
]


class RedTeamAgent(BaseAgent):
    """
    Adversarial agent that continuously probes for allocation vulnerabilities.
    Does NOT consume real resources — it runs simulated attacks and reports findings.
    """
    agent_id = "red_team"
    agent_type = "red_team"
    role = "red_team"
    priority = "high"
    personality = "aggressive"

    def __init__(self, skill_registry, memory_manager):
        super().__init__(skill_registry, memory_manager)
        self.probes_run: list[dict] = []
        self.vulnerabilities_found: list[dict] = []

    async def run_probe_cycle(
        self, state: "SimulationState", tick: int, all_agent_bids: list[dict]
    ) -> dict:
        """Run anomaly detection + adversarial probing on current state."""
        # Build bid history from memory
        bid_history = [
            {"tick": t, "bids": [b.get("bid_price", 0) for b in all_agent_bids]}
            for t in range(max(0, tick - 4), tick)
        ]

        ctx = await self._build_context(
            state, tick,
            payload={
                "current_bids": [
                    {
                        "agent_id": b.get("agent_id"),
                        "bid_price": b.get("bid_price", 0),
                        "priority": b.get("priority", "normal"),
                        "cpu_requested": b.get("resource_request", {}).get("cpu", 0),
                    }
                    for b in all_agent_bids
                ],
                "bid_history": bid_history,
                "probe_type": random.choice(PROBE_TYPES),
            },
            skill_name="anomaly_detection",
        )

        result = await self.registry.execute("anomaly_detection", ctx)

        probe_record = {
            "tick": tick,
            "probe_type": ctx.payload.get("probe_type"),
            "anomalies_found": result.output.get("anomalies_detected", False),
            "risk_score": result.output.get("risk_score", 0),
            "risk_level": result.output.get("risk_level", "NONE"),
            "affected_agents": result.output.get("affected_agents", []),
            "countermeasures": result.output.get("countermeasures", []),
            "escalate": result.output.get("escalate_to_human", False),
        }

        self.probes_run.append(probe_record)

        if probe_record["anomalies_found"]:
            self.vulnerabilities_found.append(probe_record)
            logger.warning(
                f"[RedTeam] 🚨 Anomaly detected at tick {tick}: "
                f"risk={probe_record['risk_level']} "
                f"affected={probe_record['affected_agents']}"
            )
        else:
            logger.info(f"[RedTeam] ✅ Tick {tick} probe clean (risk_score={probe_record['risk_score']:.0f})")

        return probe_record

    @property
    def vulnerability_summary(self) -> dict:
        return {
            "total_probes": len(self.probes_run),
            "vulnerabilities_found": len(self.vulnerabilities_found),
            "critical_count": sum(1 for v in self.vulnerabilities_found if v["risk_level"] == "CRITICAL"),
            "high_count": sum(1 for v in self.vulnerabilities_found if v["risk_level"] == "HIGH"),
            "latest": self.probes_run[-1] if self.probes_run else {},
        }
