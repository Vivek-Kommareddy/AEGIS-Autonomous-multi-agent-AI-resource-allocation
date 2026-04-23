"""
Tests for the Economy Engine — pricing, budget settlement, SLA penalties.
"""

import pytest
from core.economy_engine import EconomyEngine
from core.models import ResourcePool, SimulationState, AgentSnapshot, Priority, AgentStatus


@pytest.fixture
def engine():
    return EconomyEngine()


@pytest.fixture
def state_with_agents():
    pool = ResourcePool(
        total_cpu=128, total_gpu=32, total_memory_gb=1024,
        cpu_available=128, gpu_available=32, memory_available_gb=1024,
    )
    state = SimulationState(
        tick=1, budget_total=5000, budget_remaining=5000,
        resource_pool=pool,
    )
    state.agents = {
        "fraud_detection": AgentSnapshot(
            agent_id="fraud_detection", agent_type="fraud_detection",
            priority=Priority.CRITICAL, status=AgentStatus.ALLOCATED,
        ),
        "analytics": AgentSnapshot(
            agent_id="analytics", agent_type="analytics",
            priority=Priority.NORMAL, status=AgentStatus.ALLOCATED,
        ),
    }
    return state


class TestEconomyPricing:
    def test_allocation_cost_calculation(self, engine):
        from core.models import ResourceAllocation
        alloc = ResourceAllocation(agent_id="test", cpu=10, gpu=2, memory_gb=64)
        cost = engine.compute_allocation_cost(alloc)
        expected = 10 * 2.5 + 2 * 15.0 + 64 * 0.5
        assert cost == pytest.approx(expected)

    def test_zero_allocation_zero_cost(self, engine):
        from core.models import ResourceAllocation
        alloc = ResourceAllocation(agent_id="test", cpu=0, gpu=0, memory_gb=0)
        assert engine.compute_allocation_cost(alloc) == 0.0

    def test_gpu_heavy_allocation_more_expensive(self, engine):
        from core.models import ResourceAllocation
        cpu_alloc = ResourceAllocation(agent_id="t", cpu=32, gpu=0, memory_gb=0)
        gpu_alloc = ResourceAllocation(agent_id="t", cpu=0, gpu=32, memory_gb=0)
        assert engine.compute_allocation_cost(gpu_alloc) > engine.compute_allocation_cost(cpu_alloc)

    def test_price_sheet_has_all_components(self, engine):
        sheet = engine.get_price_sheet()
        assert "cpu_per_core_per_tick" in sheet
        assert "gpu_per_unit_per_tick" in sheet
        assert "memory_per_gb_per_tick" in sheet
        assert "sla_violation_penalty" in sheet


class TestEconomySettlement:
    def test_budget_decreases_after_settlement(self, engine, state_with_agents):
        allocations = {
            "fraud_detection": {"cpu": 12, "gpu": 4, "memory_gb": 64, "satisfaction_pct": 100},
            "analytics": {"cpu": 20, "gpu": 6, "memory_gb": 128, "satisfaction_pct": 85},
        }
        initial_budget = state_with_agents.budget_remaining
        result = engine.settle_tick(state_with_agents, allocations, {})
        assert result.budget_remaining < initial_budget

    def test_history_point_recorded(self, engine, state_with_agents):
        allocations = {"fraud_detection": {"cpu": 12, "gpu": 4, "memory_gb": 64, "satisfaction_pct": 95}}
        result = engine.settle_tick(state_with_agents, allocations, {})
        assert len(result.history) == 1
        assert "tick" in result.history[0]
        assert "efficiency_pct" in result.history[0]

    def test_sla_breach_adds_penalty(self, engine, state_with_agents):
        # Fraud detection at 60% satisfaction → SLA breach
        allocations = {
            "fraud_detection": {"cpu": 7, "gpu": 2, "memory_gb": 38, "satisfaction_pct": 60},
        }
        initial_budget = state_with_agents.budget_remaining
        result = engine.settle_tick(state_with_agents, allocations, {})
        # Penalty applied — budget decreases MORE than just resource cost
        cost_without_penalty = (7 * 2.5 + 2 * 15.0 + 38 * 0.5)
        assert initial_budget - result.budget_remaining > cost_without_penalty

    def test_sla_breach_counter_increments(self, engine, state_with_agents):
        allocations = {
            "fraud_detection": {"cpu": 4, "gpu": 1, "memory_gb": 20, "satisfaction_pct": 50},
        }
        result = engine.settle_tick(state_with_agents, allocations, {})
        assert result.total_sla_breaches > 0

    def test_budget_cannot_go_negative(self, engine, state_with_agents):
        state_with_agents.budget_remaining = 5.0  # Almost empty
        allocations = {
            "fraud_detection": {"cpu": 100, "gpu": 30, "memory_gb": 900, "satisfaction_pct": 100},
        }
        result = engine.settle_tick(state_with_agents, allocations, {})
        assert result.budget_remaining >= 0.0

    def test_reset_tick_restores_resources(self, engine, state_with_agents):
        state_with_agents.resource_pool.cpu_available = 0  # Simulated as fully used
        result = engine.reset_tick_resources(state_with_agents)
        assert result.resource_pool.cpu_available == result.resource_pool.total_cpu
