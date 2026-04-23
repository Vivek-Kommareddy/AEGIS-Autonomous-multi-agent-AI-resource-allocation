"""
Skill: carbon_optimization — ESG-aware resource allocation.

Every resource allocation has a carbon footprint. This skill:
  - Calculates CO2e per allocation (based on cloud region carbon intensity)
  - Trades off cost vs carbon vs performance (the "green triangle")
  - Recommends time-shifting workloads to low-carbon windows
  - Tracks Scope 2 emissions per service per tick
  - Generates ESG reporting data for board-level sustainability goals

ESG compliance is now a board-level mandate at Fortune 500 companies.
Carbon-aware computing is the next frontier in enterprise resource management.
"""

from ..base_skill import BaseSkill, SkillContext


class CarbonOptimizationSkill(BaseSkill):
    name = "carbon_optimization"
    version = "2.0.0"
    description = (
        "ESG-aware resource allocation that minimizes carbon footprint alongside cost. "
        "Tracks Scope 2 emissions per service, recommends green computing windows, "
        "and generates board-level ESG reporting data."
    )

    # Carbon intensity by cloud region (gCO2eq per kWh) — 2026 estimates
    REGION_CARBON = {
        "us-east-1": 385,      # Virginia (coal mix)
        "us-west-2": 95,       # Oregon (hydroelectric)
        "eu-west-1": 215,      # Ireland (wind heavy)
        "ap-southeast-1": 410, # Singapore (gas)
        "us-east-2": 420,      # Ohio (coal)
    }

    output_schema = {
        "type": "object",
        "required": ["carbon_score", "co2e_grams_per_tick", "recommendation", "confidence"],
        "properties": {
            "reasoning":                  {"type": "string"},
            "carbon_score":               {"type": "number"},
            "co2e_grams_per_tick":        {"type": "number"},
            "green_alternative":          {"type": "object"},
            "green_savings_pct":          {"type": "number"},
            "recommend_time_shift":       {"type": "boolean"},
            "optimal_window_tick":        {"type": "integer"},
            "recommendation":             {"type": "string"},
            "scope2_emissions_breakdown": {"type": "object"},
            "esg_rating":                 {"type": "string", "enum": ["A", "B", "C", "D", "F"]},
            "confidence":                 {"type": "number"},
        },
    }

    system_prompt = (
        "You are an ESG and carbon optimization AI for enterprise cloud infrastructure. "
        "Calculate Scope 2 emissions for each resource allocation. "
        "Recommend green alternatives that reduce CO2e by ≥15% without SLA impact. "
        "Time-shift deferrable workloads to low-carbon windows. "
        "Respond only with valid JSON."
    )

    def _build_user_prompt(self, ctx: SkillContext) -> str:
        allocations = ctx.payload.get("allocations", {})
        region = ctx.payload.get("cloud_region", "us-east-1")
        carbon_intensity = self.REGION_CARBON.get(region, 350)
        return (
            f"Carbon optimization analysis for tick {ctx.tick}.\n"
            f"Region: {region} (carbon intensity: {carbon_intensity} gCO2eq/kWh)\n"
            f"Proposed allocations: {allocations}\n"
            f"Budget remaining: ${ctx.system_state.get('budget_remaining', 0):.0f}\n\n"
            f"Calculate CO2e for each allocation (assume 1 CPU-hour = 0.15 kWh, "
            f"1 GPU-hour = 0.3 kWh, 1 GB-RAM-hour = 0.001 kWh). "
            f"Recommend green alternatives. Can any workloads shift to us-west-2 (Oregon)? "
            f"Rate ESG compliance A-F. Respond only with valid JSON."
        )
