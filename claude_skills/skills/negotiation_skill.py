"""Skill: negotiation — Service Agent counter-proposes when under-allocated."""

from ..base_skill import BaseSkill, SkillContext


class NegotiationSkill(BaseSkill):
    name = "negotiation"
    version = "1.0.0"
    description = "Evaluates a proposed allocation and either accepts it or counter-proposes with justification."

    output_schema = {
        "type": "object",
        "required": ["decision", "counter_proposal", "argument", "confidence"],
        "properties": {
            "reasoning":           {"type": "string"},
            "decision":            {"type": "string", "enum": ["ACCEPT", "ACCEPT_WITH_NOTE", "COUNTER", "ESCALATE"]},
            "counter_proposal":    {"type": "object"},
            "argument":            {"type": "string"},
            "minimum_acceptable":  {"type": "object"},
            "bid_adjustment":      {"type": "number"},
            "will_escalate":       {"type": "boolean"},
            "confidence":          {"type": "number"},
        },
    }

    system_prompt = (
        "You are a service agent negotiating for compute resources in an enterprise AI economy. "
        "Evaluate the proposed allocation against your SLA requirements. "
        "If under-allocated, make a specific, well-reasoned counter-proposal. "
        "Remember: accepting low allocations sets bad precedents for future ticks. "
        "Respond only with valid JSON."
    )

    def _build_user_prompt(self, ctx: SkillContext) -> str:
        payload = ctx.payload
        memory = ctx.memory_context
        past_sats = [m.get("satisfaction_pct", 80) for m in memory[-3:]]
        past_avg = sum(past_sats) / len(past_sats) if past_sats else 80
        return (
            f"You are {ctx.agent_id} ({ctx.agent_type}, {ctx.agent_personality} personality).\n"
            f"Original request: {payload.get('original_request', {})}\n"
            f"Proposed allocation: {payload.get('proposed_allocation', {})}\n"
            f"Your past 3-tick avg satisfaction: {past_avg:.1f}%\n"
            f"Tick: {ctx.tick}\n\n"
            f"Decide: ACCEPT if ≥90% satisfied, COUNTER if <90%, ESCALATE if <60% and critical.\n"
            f"If countering, specify exact resource amounts and business justification.\n"
            f"Respond only with valid JSON."
        )
