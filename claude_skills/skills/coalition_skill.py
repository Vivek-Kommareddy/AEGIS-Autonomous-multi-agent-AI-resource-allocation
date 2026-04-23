"""
Skill: coalition_formation — Game-theoretic agent coalition formation.

Agents can form temporary coalitions to share resources and achieve
combined objectives that neither could achieve alone.

Based on cooperative game theory (Shapley values, core stability).
Coalition members pool their resource requests and negotiate as a bloc.

Example: Analytics + MLTraining form a GPU coalition to get 20 GPUs
         instead of each getting 6 individually.
"""

from ..base_skill import BaseSkill, SkillContext


class CoalitionFormationSkill(BaseSkill):
    name = "coalition_formation"
    version = "2.0.0"
    description = (
        "Uses cooperative game theory to evaluate and propose agent coalitions. "
        "Agents pool resource requests and negotiate as a bloc — "
        "achieving allocations impossible individually. Based on Shapley value analysis."
    )

    output_schema = {
        "type": "object",
        "required": ["should_form_coalition", "confidence"],
        "properties": {
            "reasoning":               {"type": "string"},
            "should_form_coalition":   {"type": "boolean"},
            "coalition_members":       {"type": "array", "items": {"type": "string"}},
            "combined_request":        {"type": "object"},
            "individual_benefit_pct":  {"type": "number"},
            "coalition_benefit_pct":   {"type": "number"},
            "shapley_values":          {"type": "object"},
            "coalition_stability":     {"type": "string", "enum": ["STABLE", "UNSTABLE", "CONTESTED"]},
            "duration_ticks":          {"type": "integer"},
            "exit_conditions":         {"type": "array", "items": {"type": "string"}},
            "confidence":              {"type": "number"},
        },
    }

    system_prompt = (
        "You are a cooperative game theory AI. Evaluate whether forming an agent coalition "
        "increases total resource allocation using Shapley value analysis. "
        "A coalition is worth forming only if the combined allocation exceeds individual allocations. "
        "Respond only with valid JSON."
    )

    def _build_user_prompt(self, ctx: SkillContext) -> str:
        potential_partners = ctx.payload.get("potential_partners", [])
        own_allocation = ctx.payload.get("own_allocation_pct", 75)
        return (
            f"Coalition analysis for {ctx.agent_id}.\n"
            f"Own allocation satisfaction: {own_allocation}%\n"
            f"Potential coalition partners: {potential_partners}\n"
            f"Tick: {ctx.tick}, State: {ctx.system_state}\n\n"
            f"Should {ctx.agent_id} form a coalition? With whom? "
            f"Calculate Shapley values for each potential member. "
            f"What is the combined resource request? Is the coalition stable? "
            f"Respond only with valid JSON."
        )
