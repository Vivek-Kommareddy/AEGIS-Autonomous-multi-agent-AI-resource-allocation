"""Skill: resource_request — Agent formulates a resource request with AI reasoning."""

from ..base_skill import BaseSkill, SkillContext


class ResourceRequestSkill(BaseSkill):
    name = "resource_request"
    version = "1.0.0"
    description = "Formulates a justified resource request based on agent type, SLA requirements, and system state."

    input_schema = {
        "type": "object",
        "properties": {
            "current_load": {"type": "number"},
            "tick": {"type": "integer"},
        },
    }

    output_schema = {
        "type": "object",
        "required": ["resource_request", "priority", "bid_price", "justification", "confidence"],
        "properties": {
            "reasoning":         {"type": "string"},
            "resource_request":  {"type": "object"},
            "priority":          {"type": "string", "enum": ["critical", "high", "normal", "low"]},
            "urgency":           {"type": "string"},
            "sla_requirement":   {"type": "string"},
            "bid_price":         {"type": "number"},
            "justification":     {"type": "string"},
            "can_defer":         {"type": "boolean"},
            "defer_until_tick":  {"type": ["integer", "null"]},
            "confidence":        {"type": "number"},
        },
    }

    system_prompt = (
        "You are an enterprise service agent requesting compute resources. "
        "Your goal is to acquire the resources your service needs to meet its SLAs. "
        "Be specific about technical requirements and business impact of under-allocation. "
        "Respond with a valid JSON object."
    )

    def _build_user_prompt(self, ctx: SkillContext) -> str:
        state = ctx.system_state
        return (
            f"You are {ctx.agent_id} ({ctx.agent_type}), a {ctx.priority_tier}-priority service.\n"
            f"Current system state:\n"
            f"  - Budget remaining: ${state.get('budget_remaining', 0):.0f} / ${state.get('budget_total', 0):.0f}\n"
            f"  - CPU pool: {state.get('cpu_available', 0)} / {state.get('total_cpu', 128)} cores free\n"
            f"  - GPU pool: {state.get('gpu_available', 0)} / {state.get('total_gpu', 32)} GPUs free\n"
            f"  - Memory: {state.get('memory_available_gb', 0)} / {state.get('total_memory_gb', 1024)} GB free\n"
            f"  - Simulation tick: {ctx.tick}\n\n"
            f"Formulate your resource request for this tick. "
            f"Include CPU, GPU, memory_gb, and network_mbps. "
            f"Provide a bid price (cost per tick) and business justification. "
            f"Respond ONLY with valid JSON."
        )
