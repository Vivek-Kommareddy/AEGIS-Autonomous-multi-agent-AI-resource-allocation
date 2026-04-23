"""
Integration tests for the Simulation Engine.
Tests the full tick execution pipeline end-to-end (using mock Claude).
"""

import asyncio
import pytest
from unittest.mock import AsyncMock

from core.simulation_engine import SimulationEngine
from core.economy_engine import EconomyEngine
from core.communication_layer import CommunicationLayer
from agents.service_agents import FraudDetectionAgent, PaymentsAPIAgent, AnalyticsAgent, MLTrainingAgent
from agents.cost_controller import CostControllerAgent
from agents.reliability_agent import ReliabilityAgent
from agents.allocator_agent import AllocatorAgent
from agents.mediator_agent import MediatorAgent


@pytest.fixture
def all_agents(skill_registry, memory_manager):
    return [
        FraudDetectionAgent(skill_registry, memory_manager),
        PaymentsAPIAgent(skill_registry, memory_manager),
        AnalyticsAgent(skill_registry, memory_manager),
        MLTrainingAgent(skill_registry, memory_manager),
        CostControllerAgent(skill_registry, memory_manager),
        ReliabilityAgent(skill_registry, memory_manager),
        AllocatorAgent(skill_registry, memory_manager),
        MediatorAgent(skill_registry, memory_manager),
    ]


@pytest.fixture
def broadcast_mock():
    return AsyncMock()


@pytest.fixture
def sim_engine(all_agents, economy_engine, comm_layer, broadcast_mock):
    return SimulationEngine(
        agents=all_agents,
        economy_engine=economy_engine,
        comm_layer=comm_layer,
        broadcast_fn=broadcast_mock,
    )


@pytest.mark.asyncio
class TestSimulationEngine:
    async def test_initial_state_is_not_running(self, sim_engine):
        assert sim_engine.state.is_running is False
        assert sim_engine.state.tick == 0

    async def test_single_tick_executes(self, sim_engine):
        await sim_engine._run_tick(0)
        assert sim_engine.state.tick == 0  # tick not incremented by _run_tick itself
        # State should have agent snapshots after first tick
        assert len(sim_engine.state.agents) > 0

    async def test_tick_records_history(self, sim_engine):
        await sim_engine._run_tick(0)
        assert len(sim_engine.state.history) == 1
        entry = sim_engine.state.history[0]
        assert "tick" in entry
        assert "efficiency_pct" in entry

    async def test_three_ticks_build_history(self, sim_engine):
        for tick in range(3):
            await sim_engine._run_tick(tick)
        assert len(sim_engine.state.history) == 3

    async def test_broadcast_called_after_each_tick(self, sim_engine, broadcast_mock):
        await sim_engine._run_tick(0)
        assert broadcast_mock.called

    async def test_budget_decreases_after_tick(self, sim_engine):
        initial_budget = sim_engine.state.budget_remaining
        await sim_engine._run_tick(0)
        assert sim_engine.state.budget_remaining < initial_budget

    async def test_reset_clears_state(self, sim_engine):
        await sim_engine._run_tick(0)
        await sim_engine.reset()
        assert sim_engine.state.tick == 0
        assert sim_engine.state.budget_remaining == sim_engine.state.budget_total

    async def test_state_broadcast_dict_structure(self, sim_engine):
        state_dict = sim_engine.get_state()
        assert "tick" in state_dict
        assert "budget_remaining" in state_dict
        assert "resource_pool" in state_dict
        assert "agents" in state_dict
        assert "history" in state_dict
        assert "overall_efficiency_pct" in state_dict

    async def test_agents_all_initialize_in_state(self, sim_engine):
        await sim_engine._run_tick(0)
        # All 4 service agents should appear in state
        agent_ids = set(sim_engine.state.agents.keys())
        for expected in ["fraud_detection", "payments_api", "analytics", "ml_training"]:
            assert expected in agent_ids, f"{expected} not found in state.agents"

    async def test_communication_layer_logs_messages(self, sim_engine):
        await sim_engine._run_tick(0)
        messages = sim_engine.comm.get_recent_messages(100)
        assert len(messages) > 0
