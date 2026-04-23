"""
Skill: load_forecast — Predictive load forecasting using trend analysis.

This is the key differentiator: agents don't REACT to resource pressure,
they PREDICT it and pre-bid before contention happens.

Uses past tick history to forecast next-tick demand using:
  - Exponential moving average
  - Trend detection (RISING / STABLE / FALLING)
  - Seasonal patterns (business hours, batch windows)
  - Anomaly-adjusted forecasts
"""

from ..base_skill import BaseSkill, SkillContext


class LoadForecastSkill(BaseSkill):
    name = "load_forecast"
    version = "2.0.0"
    description = (
        "Predicts next-tick resource demand using historical trend analysis. "
        "Enables agents to PRE-BID before resource contention occurs — "
        "a decisive advantage in competitive allocation auctions."
    )

    output_schema = {
        "type": "object",
        "required": ["predicted_demand", "trend", "confidence", "forecast_horizon_ticks"],
        "properties": {
            "reasoning":                 {"type": "string"},
            "predicted_demand":          {"type": "object"},
            "trend":                     {"type": "string", "enum": ["RISING", "STABLE", "FALLING", "VOLATILE"]},
            "trend_velocity":            {"type": "number"},
            "confidence":                {"type": "number"},
            "forecast_horizon_ticks":    {"type": "integer"},
            "seasonal_factor":           {"type": "number"},
            "anomaly_probability":       {"type": "number"},
            "pre_bid_recommendation":    {"type": "boolean"},
            "pre_bid_premium_pct":       {"type": "number"},
            "risk_factors":              {"type": "array", "items": {"type": "string"}},
        },
    }

    system_prompt = (
        "You are a predictive AI system specializing in resource demand forecasting. "
        "Analyze historical allocation patterns to predict future demand. "
        "Your predictions directly influence pre-bidding strategy — accuracy matters. "
        "Respond only with valid JSON."
    )

    def _build_user_prompt(self, ctx: SkillContext) -> str:
        history = ctx.memory_context
        trend_data = [
            {"tick": m.get("tick", 0), "satisfaction_pct": m.get("satisfaction_pct", 80)}
            for m in history[-8:]
        ]
        return (
            f"Forecast resource demand for {ctx.agent_id} ({ctx.agent_type}).\n"
            f"Current tick: {ctx.tick}\n"
            f"Historical allocation satisfaction: {trend_data}\n"
            f"System state: {ctx.system_state}\n\n"
            f"Predict demand for next 3 ticks. "
            f"Should this agent pre-bid? By what premium? "
            f"Detect any seasonal patterns or anomalies. "
            f"Respond only with valid JSON."
        )
