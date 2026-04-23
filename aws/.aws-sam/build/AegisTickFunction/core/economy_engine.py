"""
Economy Engine — Manages pricing, budget enforcement, and resource cost accounting.

This is the "financial layer" of the ARCHON simulation:
  - Computes resource costs from allocations
  - Enforces budget constraints
  - Applies SLA penalties for violations
  - Tracks spending history
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from .config import config
from .models import ResourceAllocation, SimulationState

if TYPE_CHECKING:
    from ..agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)


class EconomyEngine:
    """
    Handles all financial aspects of the enterprise resource economy.
    """

    def __init__(self):
        self.cpu_price = config.cpu_price_per_core
        self.gpu_price = config.gpu_price_per_unit
        self.memory_price = config.memory_price_per_gb
        self.sla_penalty = config.sla_penalty_per_violation

    def compute_allocation_cost(self, allocation: ResourceAllocation) -> float:
        """Calculate the cost of a given resource allocation per tick."""
        return (
            allocation.cpu * self.cpu_price
            + allocation.gpu * self.gpu_price
            + allocation.memory_gb * self.memory_price
        )

    def compute_request_cost(self, request: dict) -> float:
        """Calculate the cost if a full resource request were granted."""
        return (
            request.get("cpu", 0) * self.cpu_price
            + request.get("gpu", 0) * self.gpu_price
            + request.get("memory_gb", 0) * self.memory_price
        )

    def settle_tick(
        self,
        state: SimulationState,
        allocations: dict[str, dict],
        requests: dict[str, dict],
    ) -> SimulationState:
        """
        Settle the economy for a completed tick:
          1. Compute costs for each allocation
          2. Deduct from budget
          3. Apply SLA penalties where allocation was insufficient
          4. Update resource pool availability
          5. Record history point for charts
        """
        tick_cost = 0.0
        sla_penalties = 0.0
        cpu_used = 0
        gpu_used = 0
        mem_used = 0

        for agent_id, alloc in allocations.items():
            cost = (
                alloc.get("cpu", 0) * self.cpu_price
                + alloc.get("gpu", 0) * self.gpu_price
                + alloc.get("memory_gb", 0) * self.memory_price
            )
            tick_cost += cost

            # Update agent snapshot
            if agent_id in state.agents:
                state.agents[agent_id].cost_this_tick = round(cost, 2)
                sat = alloc.get("satisfaction_pct", 100.0)
                state.agents[agent_id].satisfaction_pct = round(sat, 1)

                # SLA penalty for critical services under-allocated
                agent_type = state.agents[agent_id].agent_type
                if agent_type in ("fraud_detection", "payments_api") and sat < 85:
                    penalty = self.sla_penalty * ((85 - sat) / 85)
                    sla_penalties += penalty
                    state.agents[agent_id].sla_breaches += 1
                    state.total_sla_breaches += 1
                    logger.warning(
                        f"SLA breach for {agent_id}: {sat:.1f}% allocation — penalty ${penalty:.2f}"
                    )

            # Accumulate resource usage
            cpu_used += alloc.get("cpu", 0)
            gpu_used += alloc.get("gpu", 0)
            mem_used += alloc.get("memory_gb", 0)

        total_deduction = tick_cost + sla_penalties
        state.budget_remaining = max(0.0, state.budget_remaining - total_deduction)
        state.budget_spent_total += total_deduction
        state.cost_per_tick = round(tick_cost, 2)

        # Update resource pool
        pool = state.resource_pool
        pool.cpu_available = max(0, pool.total_cpu - cpu_used)
        pool.gpu_available = max(0, pool.total_gpu - gpu_used)
        pool.memory_available_gb = max(0, pool.total_memory_gb - mem_used)

        # Compute overall efficiency (avg satisfaction across agents)
        sats = [
            state.agents[aid].satisfaction_pct
            for aid in state.agents
            if state.agents[aid].satisfaction_pct > 0
        ]
        state.overall_efficiency_pct = round(sum(sats) / len(sats), 1) if sats else 0.0

        # Record history point for timeline charts
        state.history.append({
            "tick": state.tick,
            "cpu_utilization": round(pool.cpu_utilization_pct, 1),
            "gpu_utilization": round(pool.gpu_utilization_pct, 1),
            "memory_utilization": round(pool.memory_utilization_pct, 1),
            "budget_remaining": round(state.budget_remaining, 2),
            "cost_per_tick": round(tick_cost, 2),
            "efficiency_pct": state.overall_efficiency_pct,
            "sla_breaches": state.total_sla_breaches,
        })

        logger.info(
            f"Tick {state.tick} settled: cost=${tick_cost:.2f}, "
            f"penalties=${sla_penalties:.2f}, "
            f"budget_remaining=${state.budget_remaining:.2f}, "
            f"efficiency={state.overall_efficiency_pct:.1f}%"
        )

        return state

    def reset_tick_resources(self, state: SimulationState) -> SimulationState:
        """Reset the resource pool at the start of a new tick (resources don't carry over)."""
        pool = state.resource_pool
        pool.cpu_available = pool.total_cpu
        pool.gpu_available = pool.total_gpu
        pool.memory_available_gb = pool.total_memory_gb
        pool.network_available_mbps = pool.total_network_mbps
        return state

    def get_price_sheet(self) -> dict:
        return {
            "cpu_per_core_per_tick": self.cpu_price,
            "gpu_per_unit_per_tick": self.gpu_price,
            "memory_per_gb_per_tick": self.memory_price,
            "sla_violation_penalty": self.sla_penalty,
        }
