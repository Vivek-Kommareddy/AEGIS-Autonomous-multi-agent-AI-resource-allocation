"""Skill: strategy_update — Agents learn from outcomes and adapt future strategy."""

from ..base_skill import BaseSkill, SkillContext


class StrategyUpdateSkill(BaseSkill):
    name = "strategy_update"
    version = "1.0.0"
    description = "Analyzes a tick's outcome and updates the agent's bidding strategy for future ticks."

    output_schema = {
        "type": "object",
        "required": ["satisfaction_this_tick", "trend", "strategy_shift", "new_bid_multiplier", "confidence"],
        "properties": {
            "reasoning":           {"type": "string"},
            "satisfaction_this_tick": {"type": "number"},
            "trend":               {"type": "string", "enum": ["IMPROVING", "STABLE", "DECLINING"]},
            "strategy_shift":      {"type": "string"},
            "new_bid_multiplier":  {"type": "number"},
            "lessons_learned":     {"type": "array", "items": {"type": "string"}},
            "memory_entry":        {"type": "object"},
            "confidence":          {"type": "number"},
        },
    }

    system_prompt = (
        "You are a learning agent in an enterprise resource economy. "
        "After each allocation tick, you analyze your outcome and adapt your strategy. "
        "The goal: improve your allocation satisfaction over time through smarter bidding. "
        "Respond only with valid JSON."
    )

    def _build_user_prompt(self, ctx: SkillContext) -> str:
        payload = ctx.payload
        memory = ctx.memory_context
        return (
            f"Strategy review for {ctx.agent_id} after tick {ctx.tick}.\n\n"
            f"Original request: {payload.get('original_request', {})}\n"
            f"Final allocation received: {payload.get('final_allocation', {})}\n"
            f"Recent history ({len(memory)} records): "
            f"{[m.get('satisfaction_pct', '?') for m in memory[-5:]]}\n\n"
            f"Analyze the outcome. Did we get enough? Are we trending up or down? "
            f"Decide whether to INCREASE_BID, REDUCE_BID, SHIFT_TO_NEGOTIATION, or MAINTAIN. "
            f"Set a bid_multiplier (0.7–1.5) for next tick. "
            f"Respond only with valid JSON."
        )
