"""
Pytest fixtures shared across all Aegis test modules.
"""

import asyncio
import sys
import os
import pytest
import pytest_asyncio

# ── Path setup ──────────────────────────────────────────────────────────────
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from claude_skills import SkillRegistry, SkillContext, get_claude_client
from claude_skills.claude_client import MockClaudeClient
from core.models import ResourcePool, SimulationState, AgentSnapshot, Priority, AgentStatus
from core.economy_engine import EconomyEngine
from core.communication_layer import CommunicationLayer
from memory.memory_manager import MemoryManager


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_client():
    return MockClaudeClient()


@pytest.fixture
def skill_registry(mock_client):
    return SkillRegistry(mock_client)


@pytest.fixture
async def memory_manager(tmp_path):
    mgr = MemoryManager(db_path=str(tmp_path / "test_memory.db"))
    await mgr.initialize()
    return mgr


@pytest.fixture
def economy_engine():
    return EconomyEngine()


@pytest.fixture
def comm_layer():
    return CommunicationLayer()


@pytest.fixture
def base_state():
    pool = ResourcePool(
        total_cpu=128, total_gpu=32, total_memory_gb=1024,
        cpu_available=128, gpu_available=32, memory_available_gb=1024,
    )
    return SimulationState(
        tick=0, max_ticks=10,
        budget_total=5000.0, budget_remaining=5000.0,
        resource_pool=pool,
    )


@pytest.fixture
def populated_state(base_state):
    """State with agent snapshots already initialized."""
    agents = {
        "fraud_detection": AgentSnapshot(
            agent_id="fraud_detection", agent_type="fraud_detection",
            priority=Priority.CRITICAL, status=AgentStatus.IDLE,
        ),
        "analytics": AgentSnapshot(
            agent_id="analytics", agent_type="analytics",
            priority=Priority.NORMAL, status=AgentStatus.IDLE,
        ),
    }
    base_state.agents = agents
    return base_state


def make_context(
    agent_id="fraud_detection",
    agent_type="fraud_detection",
    personality="balanced",
    priority="critical",
    payload=None,
    tick=1,
    budget_remaining=2000,
) -> SkillContext:
    return SkillContext(
        agent_id=agent_id,
        agent_type=agent_type,
        agent_personality=personality,
        priority_tier=priority,
        payload=payload or {},
        system_state={
            "budget_remaining": budget_remaining,
            "budget_total": 5000,
            "total_cpu": 128, "cpu_available": 80,
            "total_gpu": 32, "gpu_available": 20,
            "total_memory_gb": 1024, "memory_available_gb": 600,
            "overall_efficiency_pct": 75.0,
            "total_sla_breaches": 0,
        },
        memory_context=[],
        tick=tick,
    )
