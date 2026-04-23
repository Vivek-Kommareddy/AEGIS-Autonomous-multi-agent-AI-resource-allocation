"""Skill: allocation_proposal — Resource Allocator proposes initial fair allocation."""

from ..base_skill import BaseSkill, SkillContext


class AllocationProposalSkill(BaseSkill):
    name = "allocation_proposal"
    version = "1.0.0"
    description = "Proposes an initial resource allocation across all agents using priority-weighted optimization."

    output_schema = {
        "type": "object",
        "required": ["allocations", "resources_used", "overall_efficiency_pct", "is_final", "confidence"],
        "properties": {
            "reasoning":               {"type": "string"},
            "allocations":             {"type": "object"},
            "resources_used":          {"type": "object"},
            "overall_efficiency_pct":  {"type": "number"},
            "budget_verdict":          {"type": "string"},
            "is_final":                {"type": "boolean"},
            "open_for_negotiation":    {"type": "boolean"},
            "confidence":              {"type": "number"},
        },
    }

    system_prompt = (
        "You are the Resource Allocator agent. Your goal is to maximize overall system efficiency "
        "while respecting budget constraints and SLA requirements. "
        "Use priority-weighted allocation: critical > high > normal > low. "
        "Respond only with valid JSON."
    )

    def _build_user_prompt(self, ctx: SkillContext) -> str:
        state = ctx.system_state
        payload = ctx.payload
        return (
            f"Propose resource allocations for tick {ctx.tick}.\n"
            f"Available resources:\n"
            f"  CPU: {state.get('cpu_available', 128)} cores\n"
            f"  GPU: {state.get('gpu_available', 32)} units\n"
            f"  Memory: {state.get('memory_available_gb', 1024)} GB\n"
            f"  Budget remaining: ${state.get('budget_remaining', 1000):.2f}\n\n"
            f"All requests: {payload.get('requests', [])}\n"
            f"Budget verdict: {payload.get('budget_verdict', 'WITHIN_BUDGET')}\n"
            f"SLA override required: {payload.get('sla_override_cost', False)}\n\n"
            f"Allocate resources fairly. Mark is_final=false (open to negotiation). "
            f"Respond only with valid JSON."
        )
