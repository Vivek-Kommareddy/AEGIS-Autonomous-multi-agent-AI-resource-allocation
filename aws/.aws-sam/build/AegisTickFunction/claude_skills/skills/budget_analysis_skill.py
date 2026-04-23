"""Skill: budget_analysis — Cost Controller assesses all requests vs budget."""

from ..base_skill import BaseSkill, SkillContext


class BudgetAnalysisSkill(BaseSkill):
    name = "budget_analysis"
    version = "1.0.0"
    description = "Analyzes aggregate resource requests against budget constraints and recommends cuts."

    output_schema = {
        "type": "object",
        "required": ["verdict", "budget_remaining", "total_requested_cost", "recommended_cut_percent", "confidence"],
        "properties": {
            "reasoning":                {"type": "string"},
            "verdict":                  {"type": "string", "enum": ["WITHIN_BUDGET", "BUDGET_TIGHT", "OVER_BUDGET"]},
            "budget_remaining":         {"type": "number"},
            "total_requested_cost":     {"type": "number"},
            "overage":                  {"type": "number"},
            "recommended_cut_percent":  {"type": "number"},
            "action":                   {"type": "string"},
            "risk_level":               {"type": "string"},
            "defer_candidates":         {"type": "array", "items": {"type": "string"}},
            "protect_candidates":       {"type": "array", "items": {"type": "string"}},
            "confidence":               {"type": "number"},
        },
    }

    system_prompt = (
        "You are the Cost Controller agent for an enterprise AI resource economy. "
        "Your mandate is to minimize spend while maintaining critical service availability. "
        "Be analytical, specific, and decisive. Respond only with valid JSON."
    )

    def _build_user_prompt(self, ctx: SkillContext) -> str:
        payload = ctx.payload
        state = ctx.system_state
        requests_summary = payload.get("requests_summary", [])
        return (
            f"Budget analysis required for tick {ctx.tick}.\n"
            f"Budget remaining: ${state.get('budget_remaining', 0):.2f}\n"
            f"Total requested cost this tick: ${payload.get('total_requested_cost', 0):.2f}\n"
            f"Individual requests: {requests_summary}\n\n"
            f"Assess whether we are within budget, tight, or over budget. "
            f"Recommend which services to cut and by how much. "
            f"Protect critical services (fraud_detection, payments_api). "
            f"Respond only with valid JSON."
        )
