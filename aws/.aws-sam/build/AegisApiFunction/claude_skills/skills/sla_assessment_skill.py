"""Skill: sla_assessment — Reliability Agent flags services at SLA risk."""

from ..base_skill import BaseSkill, SkillContext


class SLAAssessmentSkill(BaseSkill):
    name = "sla_assessment"
    version = "1.0.0"
    description = "Evaluates proposed allocations against SLA contracts and flags services at risk."

    output_schema = {
        "type": "object",
        "required": ["at_risk_services", "protected_services", "override_cost_for_critical", "confidence"],
        "properties": {
            "reasoning":                 {"type": "string"},
            "at_risk_services":          {"type": "array"},
            "protected_services":        {"type": "array"},
            "warnings":                  {"type": "array", "items": {"type": "string"}},
            "override_cost_for_critical":{"type": "boolean"},
            "total_sla_risk_score":       {"type": "number"},
            "recommendation":            {"type": "string"},
            "confidence":                {"type": "number"},
        },
    }

    system_prompt = (
        "You are the Reliability Agent for an enterprise AI system. "
        "Your mandate is to ensure critical services never violate their SLA contracts. "
        "You have authority to override budget decisions for P0/critical services. "
        "Respond only with valid JSON."
    )

    def _build_user_prompt(self, ctx: SkillContext) -> str:
        return (
            f"SLA assessment required for tick {ctx.tick}.\n"
            f"Evaluate the current resource allocation proposals and identify which "
            f"services are at risk of SLA violation.\n"
            f"Requests: {ctx.payload.get('requests', [])}\n\n"
            f"Critical SLAs to protect:\n"
            f"  - fraud_detection: P99 latency ≤ 100ms (needs ≥85% allocation)\n"
            f"  - payments_api: 10,000 TPS throughput (needs ≥90% allocation)\n"
            f"  - analytics: batch window 4h (can defer up to 3 ticks)\n"
            f"  - ml_training: 24h retraining cycle (can defer up to 5 ticks)\n\n"
            f"Flag any critical violations and specify whether to override budget constraints. "
            f"Respond only with valid JSON."
        )
