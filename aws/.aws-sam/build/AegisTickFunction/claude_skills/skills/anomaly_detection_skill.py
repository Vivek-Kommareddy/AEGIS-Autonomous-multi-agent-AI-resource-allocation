"""
Skill: anomaly_detection — Real-time anomaly detection across all agent behaviors.

Detects:
  - Bid manipulation (agent gaming the system)
  - Resource hoarding (requesting far more than needed)
  - SLA pattern violations (repeated breaches → systemic issue)
  - Budget anomalies (unexpected cost spikes)
  - Collusion patterns (agents coordinating to corner resources)
  - Zero-day behaviors (never-before-seen request patterns)
"""

from ..base_skill import BaseSkill, SkillContext


class AnomalyDetectionSkill(BaseSkill):
    name = "anomaly_detection"
    version = "2.0.0"
    description = (
        "Real-time behavioral anomaly detection across all agents. "
        "Detects bid manipulation, resource hoarding, collusion, and zero-day patterns. "
        "Triggers alerts and recommended countermeasures."
    )

    output_schema = {
        "type": "object",
        "required": ["anomalies_detected", "risk_score", "confidence"],
        "properties": {
            "reasoning":           {"type": "string"},
            "anomalies_detected":  {"type": "boolean"},
            "anomaly_list":        {"type": "array"},
            "risk_score":          {"type": "number"},
            "risk_level":          {"type": "string", "enum": ["NONE", "LOW", "MEDIUM", "HIGH", "CRITICAL"]},
            "affected_agents":     {"type": "array", "items": {"type": "string"}},
            "pattern_type":        {"type": "string"},
            "countermeasures":     {"type": "array", "items": {"type": "string"}},
            "escalate_to_human":   {"type": "boolean"},
            "confidence":          {"type": "number"},
        },
    }

    system_prompt = (
        "You are an enterprise AI security and anomaly detection system. "
        "Analyze agent behaviors for statistical deviations, manipulation, collusion, or abuse. "
        "Flag anything that deviates from baseline by more than 2 standard deviations. "
        "Be precise — false positives waste resources. Respond only with valid JSON."
    )

    def _build_user_prompt(self, ctx: SkillContext) -> str:
        current_bids = ctx.payload.get("current_bids", [])
        history = ctx.payload.get("bid_history", [])
        state = ctx.system_state
        return (
            f"Anomaly scan at tick {ctx.tick}.\n"
            f"Current agent bids: {current_bids}\n"
            f"Bid history (last 5 ticks): {history}\n"
            f"System budget remaining: ${state.get('budget_remaining', 0):.0f}\n"
            f"SLA breaches total: {state.get('total_sla_breaches', 0)}\n\n"
            f"Detect: bid inflation, resource hoarding, collusion, sudden demand spikes. "
            f"Score risk 0-100. Recommend countermeasures if risk > 50. "
            f"Respond only with valid JSON."
        )
