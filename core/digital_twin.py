"""
Digital Twin — Shadow simulation running in parallel to the live system.

The Digital Twin is an exact replica of the live simulation that runs
1 tick AHEAD to:
  1. Predict the outcome of current allocation decisions
  2. Test "what-if" scenarios without affecting production
  3. Validate mediator decisions before applying them
  4. Alert when predicted outcome diverges from actual outcome

This is a Fortune 500-grade capability: zero-risk decision testing.
Think of it as a flight simulator for your enterprise resource economy.
"""

from __future__ import annotations

import copy
import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class TwinPrediction:
    """A single prediction from the Digital Twin."""
    tick: int
    predicted_efficiency: float
    predicted_budget_remaining: float
    predicted_sla_breaches: int
    predicted_allocation_satisfactions: dict[str, float]
    confidence: float
    divergence_from_actual: Optional[float] = None  # filled in after actual tick runs
    alert_triggered: bool = False
    alert_reason: str = ""


@dataclass
class WhatIfScenario:
    """A hypothetical scenario to test in the twin."""
    name: str
    description: str = ""
    budget_multiplier: float = 1.0       # e.g. 0.5 = half budget
    cpu_multiplier: float = 1.0
    gpu_multiplier: float = 1.0
    forced_sla_breach: Optional[str] = None


class DigitalTwin:
    """
    Runs a lightweight shadow simulation 1 tick ahead of live.
    Uses simplified (non-Claude) heuristics for speed — the goal is
    prediction accuracy, not full AI reasoning depth.
    """

    DIVERGENCE_ALERT_THRESHOLD = 15.0  # % divergence triggers alert

    def __init__(self):
        self.predictions: list[TwinPrediction] = []
        self.what_if_results: dict[str, list[dict]] = {}
        self._shadow_state: dict = {}
        logger.info("Digital Twin initialized")

    def predict_next_tick(
        self,
        current_state: dict,
        current_requests: list[dict],
        budget_verdict: str,
        tick: int,
    ) -> TwinPrediction:
        """
        Predict the outcome of the next tick using heuristic simulation.
        Runs in <1ms — deterministic, no AI calls.
        """
        budget_remaining = current_state.get("budget_remaining", 1000)
        pool = current_state.get("resource_pool", {})
        total_cpu = pool.get("total_cpu", 128)
        total_gpu = pool.get("total_gpu", 32)

        # Heuristic: priority-weighted allocation
        priority_weights = {"critical": 1.0, "high": 0.85, "normal": 0.7, "low": 0.55}
        satisfactions = {}
        cpu_used = 0
        sla_breaches = 0

        for req in sorted(
            current_requests,
            key=lambda r: priority_weights.get(r.get("priority", "normal"), 0.7),
            reverse=True,
        ):
            agent_id = req.get("agent_id", "unknown")
            agent_type = req.get("agent_type", "")
            req_cpu = req.get("resource_request", {}).get("cpu", 8)
            prio = req.get("priority", "normal")

            budget_cut = 0.7 if budget_verdict == "OVER_BUDGET" else 0.85 if budget_verdict == "BUDGET_TIGHT" else 1.0
            is_critical = prio == "critical"
            cut = 1.0 if is_critical else budget_cut

            avail_cpu = max(0, total_cpu - cpu_used)
            alloc_cpu = min(int(req_cpu * cut), avail_cpu)
            cpu_used += alloc_cpu

            sat = (alloc_cpu / max(req_cpu, 1)) * 100
            satisfactions[agent_id] = round(sat, 1)

            if agent_type in ("fraud_detection", "payments_api") and sat < 80:
                sla_breaches += 1

        avg_efficiency = (
            sum(satisfactions.values()) / max(len(satisfactions), 1)
            if satisfactions else 0
        )

        # Estimated cost
        estimated_cost = sum(
            req.get("bid_price", 0) * (0.7 if budget_verdict == "OVER_BUDGET" else 0.9)
            for req in current_requests
        )
        predicted_budget = max(0, budget_remaining - estimated_cost)

        prediction = TwinPrediction(
            tick=tick + 1,
            predicted_efficiency=round(avg_efficiency, 1),
            predicted_budget_remaining=round(predicted_budget, 2),
            predicted_sla_breaches=sla_breaches,
            predicted_allocation_satisfactions=satisfactions,
            confidence=0.82 if budget_verdict == "WITHIN_BUDGET" else 0.71,
        )
        self.predictions.append(prediction)

        logger.debug(
            f"[DigitalTwin] Tick {tick + 1} prediction: "
            f"efficiency={avg_efficiency:.1f}%, "
            f"budget=${predicted_budget:.0f}, "
            f"SLA_breaches={sla_breaches}"
        )
        return prediction

    def validate_actual(self, actual_tick: int, actual_efficiency: float, actual_budget: float) -> dict:
        """
        Compare actual outcome against the prediction made for this tick.
        Triggers alert if divergence exceeds threshold.
        """
        pred = next((p for p in self.predictions if p.tick == actual_tick), None)
        if not pred:
            return {"validated": False, "reason": "No prediction found"}

        eff_divergence = abs(pred.predicted_efficiency - actual_efficiency)
        budget_divergence = abs(pred.predicted_budget_remaining - actual_budget)

        pred.divergence_from_actual = eff_divergence
        alert = eff_divergence > self.DIVERGENCE_ALERT_THRESHOLD

        if alert:
            pred.alert_triggered = True
            pred.alert_reason = (
                f"Efficiency divergence {eff_divergence:.1f}% exceeds {self.DIVERGENCE_ALERT_THRESHOLD}% threshold. "
                f"Predicted {pred.predicted_efficiency:.1f}%, actual {actual_efficiency:.1f}%."
            )
            logger.warning(f"[DigitalTwin] ⚠️  {pred.alert_reason}")

        return {
            "validated": True,
            "tick": actual_tick,
            "predicted_efficiency": pred.predicted_efficiency,
            "actual_efficiency": actual_efficiency,
            "efficiency_divergence": round(eff_divergence, 1),
            "budget_divergence": round(budget_divergence, 2),
            "alert_triggered": alert,
            "alert_reason": pred.alert_reason,
        }

    def run_what_if(self, scenario: WhatIfScenario, base_state: dict, requests: list[dict]) -> dict:
        """
        Run a hypothetical scenario and return the predicted outcome.
        Used for pre-flight checks before major allocation changes.
        """
        modified_state = copy.deepcopy(base_state)
        modified_state["budget_remaining"] *= scenario.budget_multiplier
        pool = modified_state.get("resource_pool", {})
        pool["total_cpu"] = int(pool.get("total_cpu", 128) * scenario.cpu_multiplier)
        pool["total_gpu"] = int(pool.get("total_gpu", 32) * scenario.gpu_multiplier)

        verdict = "OVER_BUDGET" if scenario.budget_multiplier < 0.7 else "WITHIN_BUDGET"
        prediction = self.predict_next_tick(modified_state, requests, verdict, tick=-1)

        result = {
            "scenario": scenario.name,
            "description": scenario.description,
            "predicted_efficiency": prediction.predicted_efficiency,
            "predicted_sla_breaches": prediction.predicted_sla_breaches,
            "predicted_budget_remaining": prediction.predicted_budget_remaining,
            "satisfactions": prediction.predicted_allocation_satisfactions,
            "viable": prediction.predicted_sla_breaches == 0 and prediction.predicted_efficiency > 60,
        }

        self.what_if_results.setdefault(scenario.name, []).append(result)
        logger.info(
            f"[DigitalTwin] What-if '{scenario.name}': "
            f"efficiency={prediction.predicted_efficiency:.1f}%, "
            f"viable={result['viable']}"
        )
        return result

    def get_summary(self) -> dict:
        if not self.predictions:
            return {"predictions_made": 0}

        alerts = [p for p in self.predictions if p.alert_triggered]
        divergences = [p.divergence_from_actual for p in self.predictions if p.divergence_from_actual is not None]
        avg_divergence = sum(divergences) / max(len(divergences), 1)

        return {
            "predictions_made": len(self.predictions),
            "alerts_triggered": len(alerts),
            "avg_divergence_pct": round(avg_divergence, 1),
            "accuracy_pct": round(max(0, 100 - avg_divergence), 1),
            "latest_prediction": {
                "tick": self.predictions[-1].tick,
                "efficiency": self.predictions[-1].predicted_efficiency,
                "confidence": self.predictions[-1].confidence,
            } if self.predictions else {},
            "what_if_scenarios_run": len(self.what_if_results),
        }
