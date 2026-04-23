"""
Tests for Agent behavior — request, negotiate, update_strategy.
"""

import pytest
from agents.service_agents import FraudDetectionAgent, PaymentsAPIAgent, AnalyticsAgent, MLTrainingAgent
from agents.cost_controller import CostControllerAgent
from agents.reliability_agent import ReliabilityAgent
from agents.allocator_agent import AllocatorAgent
from agents.mediator_agent import MediatorAgent
from core.models import ResourcePool, SimulationState


@pytest.fixture
def state():
    pool = ResourcePool(
        total_cpu=128, total_gpu=32, total_memory_gb=1024,
        cpu_available=100, gpu_available=24, memory_available_gb=800,
    )
    return SimulationState(
        tick=1, budget_total=5000, budget_remaining=3000,
        resource_pool=pool,
    )


@pytest.fixture
def fraud_agent(skill_registry, memory_manager):
    return FraudDetectionAgent(skill_registry, memory_manager)


@pytest.fixture
def payments_agent(skill_registry, memory_manager):
    return PaymentsAPIAgent(skill_registry, memory_manager)


@pytest.fixture
def analytics_agent(skill_registry, memory_manager):
    return AnalyticsAgent(skill_registry, memory_manager)


@pytest.fixture
def cost_agent(skill_registry, memory_manager):
    return CostControllerAgent(skill_registry, memory_manager)


@pytest.fixture
def reliability_agent(skill_registry, memory_manager):
    return ReliabilityAgent(skill_registry, memory_manager)


@pytest.fixture
def allocator_agent(skill_registry, memory_manager):
    return AllocatorAgent(skill_registry, memory_manager)


@pytest.fixture
def mediator_agent(skill_registry, memory_manager):
    return MediatorAgent(skill_registry, memory_manager)


class TestAgentIdentity:
    def test_fraud_agent_is_critical(self, fraud_agent):
        assert fraud_agent.priority == "critical"
        assert fraud_agent.role == "service"
        assert fraud_agent.agent_type == "fraud_detection"

    def test_payments_is_aggressive(self, payments_agent):
        assert payments_agent.personality == "aggressive"
        assert payments_agent.priority == "high"

    def test_analytics_is_conservative(self, analytics_agent):
        assert analytics_agent.personality == "conservative"
        assert analytics_agent.priority == "normal"

    def test_all_roles_distinct(self, skill_registry, memory_manager):
        agents = [
            FraudDetectionAgent(skill_registry, memory_manager),
            CostControllerAgent(skill_registry, memory_manager),
            ReliabilityAgent(skill_registry, memory_manager),
            AllocatorAgent(skill_registry, memory_manager),
            MediatorAgent(skill_registry, memory_manager),
        ]
        roles = [a.role for a in agents]
        assert len(set(roles)) == len(roles), "Each agent should have a unique role"


@pytest.mark.asyncio
class TestServiceAgentRequest:
    async def test_fraud_agent_requests_resources(self, fraud_agent, state):
        result = await fraud_agent.request_resources(state, tick=1)
        assert "agent_id" in result
        assert result["agent_id"] == "fraud_detection"
        assert "bid_price" in result
        assert result["bid_price"] > 0

    async def test_all_service_agents_can_request(self, skill_registry, memory_manager, state):
        agents = [
            FraudDetectionAgent(skill_registry, memory_manager),
            PaymentsAPIAgent(skill_registry, memory_manager),
            AnalyticsAgent(skill_registry, memory_manager),
            MLTrainingAgent(skill_registry, memory_manager),
        ]
        for agent in agents:
            result = await agent.request_resources(state, tick=1)
            assert result["agent_id"] == agent.agent_id
            assert "resource_request" in result

    async def test_request_returns_agent_type(self, fraud_agent, state):
        result = await fraud_agent.request_resources(state, tick=0)
        assert result.get("agent_type") == "fraud_detection"


@pytest.mark.asyncio
class TestNegotiation:
    async def test_agent_negotiates_when_under_allocated(self, payments_agent, state):
        original_request = {"cpu": 16, "gpu": 0, "memory_gb": 64}
        proposed = {"cpu": 8, "gpu": 0, "memory_gb": 32}  # 50% allocation
        result = await payments_agent.negotiate(state, tick=1, original_request=original_request,
                                                proposed_allocation=proposed)
        assert "decision" in result
        assert result["decision"] in ("ACCEPT", "ACCEPT_WITH_NOTE", "COUNTER", "ESCALATE")

    async def test_strategy_updates_bid_multiplier(self, analytics_agent, state):
        original = {"cpu": 30}
        final = {"cpu": 15}  # Only got 50%
        await analytics_agent.update_strategy(state, tick=1, original_request=original, final_allocation=final)
        # After poor performance, multiplier should adjust (may increase or maintain)
        assert isinstance(analytics_agent.bid_multiplier, float)
        assert 0.5 <= analytics_agent.bid_multiplier <= 2.0

    async def test_agent_reset_clears_state(self, fraud_agent):
        fraud_agent.bid_multiplier = 1.5
        fraud_agent.reset()
        assert fraud_agent.bid_multiplier == 1.0


@pytest.mark.asyncio
class TestControlAgents:
    async def test_cost_controller_analyzes_budget(self, cost_agent, state):
        requests = [
            {"agent_id": "fraud_detection", "bid_price": 150, "priority": "critical"},
            {"agent_id": "analytics", "bid_price": 200, "priority": "normal"},
        ]
        result = await cost_agent.analyze_budget(state, tick=1, requests=requests, total_requested_cost=350)
        assert "verdict" in result
        assert result["verdict"] in ("WITHIN_BUDGET", "BUDGET_TIGHT", "OVER_BUDGET")

    async def test_reliability_agent_assesses_sla(self, reliability_agent, state):
        requests = [
            {"agent_id": "fraud_detection", "agent_type": "fraud_detection",
             "resource_request": {"cpu": 12}, "priority": "critical"},
        ]
        result = await reliability_agent.assess_sla(state, tick=1, requests=requests)
        assert "at_risk_services" in result
        assert "protected_services" in result

    async def test_allocator_proposes_allocation(self, allocator_agent, state):
        requests = [
            {"agent_id": "fraud_detection", "agent_type": "fraud_detection",
             "priority": "critical", "resource_request": {"cpu": 12, "gpu": 4, "memory_gb": 64}},
        ]
        result = await allocator_agent.propose_allocation(
            state, tick=1, requests=requests, budget_result={"verdict": "WITHIN_BUDGET"},
            sla_result={"override_cost_for_critical": False, "at_risk_services": []}
        )
        assert "allocations" in result

    async def test_mediator_produces_binding_decision(self, mediator_agent, state):
        result = await mediator_agent.mediate(
            state, tick=1,
            allocation_proposal={"allocations": {"fraud_detection": {"cpu": 12, "satisfaction_pct": 90}}},
            negotiations=[],
            sla_flags=[],
            budget_verdict="WITHIN_BUDGET",
            original_requests=[],
        )
        assert "final_allocations" in result
        assert "is_binding" in result
        assert result["is_binding"] is True
