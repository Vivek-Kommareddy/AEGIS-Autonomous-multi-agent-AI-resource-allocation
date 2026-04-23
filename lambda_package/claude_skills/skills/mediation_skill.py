"""Skill: mediation_decision — Mediator Agent renders final binding allocation."""

from ..base_skill import BaseSkill, SkillContext


class MediationSkill(BaseSkill):
    name = "mediation_decision"
    version = "1.0.0"
    description = "Renders a final, binding resource allocation after evaluating all proposals, negotiations, and SLA flags."

    output_schema = {
        "type": "object",
        "required": ["final_allocations", "is_binding", "overall_satisfaction_pct", "confidence"],
        "properties": {
            "reasoning":                  {"type": "string"},
            "final_allocations":          {"type": "object"},
            "disputes_resolved":          {"type": "array", "items": {"type": "string"}},
            "overrides_applied":          {"type": "array", "items": {"type": "string"}},
            "is_binding":                 {"type": "boolean"},
            "overall_satisfaction_pct":   {"type": "number"},
            "efficiency_score":           {"type": "number"},
            "next_tick_recommendation":   {"type": "string"},
            "confidence":                 {"type": "number"},
        },
    }

    system_prompt = (
        "You are the Mediator Agent — the final authority in enterprise resource allocation disputes. "
        "Your decisions are binding. You must balance: (1) SLA obligations for critical services, "
        "(2) budget constraints set by the Cost Controller, "
        "(3) fairness across all competing agents. "
        "Document your reasoning clearly. Respond only with valid JSON."
    )

    def _build_user_prompt(self, ctx: SkillContext) -> str:
        payload = ctx.payload
        return (
            f"Final mediation required for tick {ctx.tick}.\n\n"
            f"Initial allocation proposal:\n{payload.get('allocation_proposal', {})}\n\n"
            f"Counter-proposals from agents:\n{payload.get('negotiations', [])}\n\n"
            f"SLA flags from Reliability Agent:\n{payload.get('sla_flags', [])}\n\n"
            f"Budget verdict: {payload.get('budget_verdict', 'UNKNOWN')}\n\n"
            f"Render a FINAL, BINDING allocation. Resolve all disputes. "
            f"Apply SLA overrides where required. Set is_binding=true. "
            f"Respond only with valid JSON."
        )
