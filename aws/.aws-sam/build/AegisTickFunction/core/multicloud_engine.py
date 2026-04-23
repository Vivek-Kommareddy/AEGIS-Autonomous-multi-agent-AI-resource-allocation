"""
Multi-Cloud Pricing Engine — Real-time AWS/Azure/GCP arbitrage.

Aegis doesn't just allocate resources — it decides WHICH CLOUD to run them on
based on live spot pricing, carbon intensity, and latency SLAs.

This is next-gen enterprise: automated multi-cloud arbitrage in the resource economy.

Pricing model uses 2026 approximate spot market data with realistic variance.
In production, this would connect to AWS Spot Price API, Azure Spot API, GCP Preemptible API.
"""

from __future__ import annotations

import logging
import math
import random
import time
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


# ── Cloud Pricing Models (per core/unit per hour, approximate 2026 spot) ─────

CLOUD_PRICING = {
    "aws": {
        "regions": {
            "us-east-1":      {"cpu_spot": 0.042, "gpu_spot": 0.85,  "carbon_gco2": 385, "latency_ms": 5},
            "us-west-2":      {"cpu_spot": 0.038, "gpu_spot": 0.80,  "carbon_gco2": 95,  "latency_ms": 12},
            "eu-west-1":      {"cpu_spot": 0.044, "gpu_spot": 0.92,  "carbon_gco2": 215, "latency_ms": 85},
            "ap-southeast-1": {"cpu_spot": 0.050, "gpu_spot": 1.10,  "carbon_gco2": 410, "latency_ms": 150},
        },
        "name": "AWS",
        "reliability_sla": 0.9999,
    },
    "azure": {
        "regions": {
            "eastus":         {"cpu_spot": 0.039, "gpu_spot": 0.82,  "carbon_gco2": 390, "latency_ms": 6},
            "westeurope":     {"cpu_spot": 0.041, "gpu_spot": 0.88,  "carbon_gco2": 180, "latency_ms": 80},
            "southeastasia":  {"cpu_spot": 0.048, "gpu_spot": 1.05,  "carbon_gco2": 420, "latency_ms": 155},
        },
        "name": "Azure",
        "reliability_sla": 0.9999,
    },
    "gcp": {
        "regions": {
            "us-central1":    {"cpu_spot": 0.036, "gpu_spot": 0.78,  "carbon_gco2": 370, "latency_ms": 8},
            "us-west1":       {"cpu_spot": 0.034, "gpu_spot": 0.75,  "carbon_gco2": 88,  "latency_ms": 15},
            "europe-west4":   {"cpu_spot": 0.039, "gpu_spot": 0.84,  "carbon_gco2": 195, "latency_ms": 82},
        },
        "name": "GCP",
        "reliability_sla": 0.9998,
    },
}

# Latency SLA requirements per service (ms)
LATENCY_REQUIREMENTS = {
    "fraud_detection": 20,    # Ultra-low latency — must stay in primary region
    "payments_api":    50,    # Low latency — nearby regions OK
    "analytics":       500,   # Batch — any region
    "ml_training":     1000,  # Training — any region, optimize for GPU price
}


@dataclass
class CloudOption:
    cloud: str
    region: str
    cpu_cost_per_tick: float
    gpu_cost_per_tick: float
    total_cost_per_tick: float
    carbon_gco2_per_tick: float
    latency_ms: int
    meets_latency_sla: bool
    score: float              # Combined cost+carbon+latency score (lower = better)


@dataclass
class ArbitrageDecision:
    agent_id: str
    agent_type: str
    winner: CloudOption
    all_options: list[CloudOption]
    savings_vs_baseline_pct: float
    carbon_savings_pct: float
    reasoning: str
    tick: int


class MultiCloudEngine:
    """
    Evaluates all cloud/region combinations for each resource request
    and recommends the optimal placement based on:
      1. Spot price (minimize cost)
      2. Carbon intensity (minimize CO2e)
      3. Latency SLA (hard constraint)
      4. Spot interruption risk (reliability)

    Scoring formula: score = cost_weight * normalized_cost
                            + carbon_weight * normalized_carbon
                            + latency_penalty (0 if SLA met, ∞ if not)
    """

    def __init__(
        self,
        cost_weight: float = 0.6,
        carbon_weight: float = 0.3,
        latency_weight: float = 0.1,
    ):
        self.cost_weight = cost_weight
        self.carbon_weight = carbon_weight
        self.latency_weight = latency_weight
        self._price_history: list[dict] = []
        self._decisions_history: list[ArbitrageDecision] = []
        self._spot_variance_seed = time.time()

    def _get_spot_price(self, base_price: float, tick: int) -> float:
        """Add realistic spot price variance (±15%) based on tick."""
        variance = math.sin(tick * 0.7) * 0.08 + random.uniform(-0.07, 0.07)
        return max(base_price * 0.7, base_price * (1 + variance))

    def evaluate_all_options(
        self,
        agent_type: str,
        cpu_requested: int,
        gpu_requested: int,
        tick: int,
    ) -> list[CloudOption]:
        """Return all viable cloud/region options for a resource request."""
        latency_req = LATENCY_REQUIREMENTS.get(agent_type, 500)
        options = []

        for cloud_name, cloud_data in CLOUD_PRICING.items():
            for region, pricing in cloud_data["regions"].items():
                cpu_spot = self._get_spot_price(pricing["cpu_spot"], tick)
                gpu_spot = self._get_spot_price(pricing["gpu_spot"], tick)
                latency = pricing["latency_ms"]
                carbon = pricing["carbon_gco2"]

                # Cost per tick (1 tick = 2 seconds ≈ 1/1800 hour)
                tick_fraction = 1 / 1800
                cpu_cost = cpu_spot * cpu_requested * tick_fraction
                gpu_cost = gpu_spot * gpu_requested * tick_fraction
                total_cost = cpu_cost + gpu_cost

                # Carbon per tick
                kwh_per_tick = (cpu_requested * 0.15 + gpu_requested * 0.3) * tick_fraction
                co2e = kwh_per_tick * carbon

                meets_sla = latency <= latency_req

                # Score (lower = better) — penalize SLA violations heavily
                latency_penalty = 0 if meets_sla else 1e6
                score = (
                    self.cost_weight * total_cost
                    + self.carbon_weight * (co2e / 1000)
                    + latency_penalty
                )

                options.append(CloudOption(
                    cloud=cloud_name,
                    region=region,
                    cpu_cost_per_tick=round(cpu_cost, 5),
                    gpu_cost_per_tick=round(gpu_cost, 5),
                    total_cost_per_tick=round(total_cost, 5),
                    carbon_gco2_per_tick=round(co2e, 2),
                    latency_ms=latency,
                    meets_latency_sla=meets_sla,
                    score=score,
                ))

        return sorted(options, key=lambda o: o.score)

    def decide(
        self,
        agent_id: str,
        agent_type: str,
        cpu_requested: int,
        gpu_requested: int,
        tick: int,
        primary_region: str = "us-east-1",
    ) -> ArbitrageDecision:
        """Pick the best cloud option and compute savings vs AWS us-east-1 baseline."""
        options = self.evaluate_all_options(agent_type, cpu_requested, gpu_requested, tick)
        winner = options[0]

        # Baseline: AWS us-east-1
        baseline = next(
            (o for o in options if o.cloud == "aws" and o.region == "us-east-1"),
            options[-1],
        )

        savings_pct = round(
            ((baseline.total_cost_per_tick - winner.total_cost_per_tick)
             / max(baseline.total_cost_per_tick, 1e-9)) * 100, 1
        )
        carbon_savings_pct = round(
            ((baseline.carbon_gco2_per_tick - winner.carbon_gco2_per_tick)
             / max(baseline.carbon_gco2_per_tick, 1e-9)) * 100, 1
        )

        reasoning = (
            f"Best option: {winner.cloud.upper()} {winner.region} "
            f"— ${winner.total_cost_per_tick * 1800:.4f}/hr, "
            f"{winner.carbon_gco2_per_tick:.1f}g CO2e/tick, "
            f"{winner.latency_ms}ms latency. "
            f"vs AWS us-east-1 baseline: {savings_pct:+.1f}% cost, "
            f"{carbon_savings_pct:+.1f}% carbon."
        )

        decision = ArbitrageDecision(
            agent_id=agent_id,
            agent_type=agent_type,
            winner=winner,
            all_options=options[:4],  # Top 4 for dashboard
            savings_vs_baseline_pct=savings_pct,
            carbon_savings_pct=carbon_savings_pct,
            reasoning=reasoning,
            tick=tick,
        )
        self._decisions_history.append(decision)
        logger.debug(f"[MultiCloud] {agent_id}: {reasoning}")
        return decision

    def get_system_summary(self, tick: int) -> dict:
        """Aggregate cloud placement decisions for dashboard."""
        recent = [d for d in self._decisions_history if d.tick == tick]
        if not recent:
            return {}

        cloud_counts: dict[str, int] = {}
        total_savings = 0.0
        total_carbon_savings = 0.0

        for d in recent:
            cloud_counts[d.winner.cloud] = cloud_counts.get(d.winner.cloud, 0) + 1
            total_savings += d.savings_vs_baseline_pct
            total_carbon_savings += d.carbon_savings_pct

        return {
            "tick": tick,
            "cloud_distribution": cloud_counts,
            "avg_cost_savings_pct": round(total_savings / max(len(recent), 1), 1),
            "avg_carbon_savings_pct": round(total_carbon_savings / max(len(recent), 1), 1),
            "decisions": [
                {
                    "agent_id": d.agent_id,
                    "cloud": d.winner.cloud,
                    "region": d.winner.region,
                    "cost_per_tick": d.winner.total_cost_per_tick,
                    "carbon_gco2": d.winner.carbon_gco2_per_tick,
                    "savings_pct": d.savings_vs_baseline_pct,
                }
                for d in recent
            ],
        }

    def get_price_history(self) -> list[dict]:
        return self._price_history
