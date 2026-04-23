"""
Core Pydantic models — the shared data structures used across all ARCHON components.
These form the "contracts" between agents, the economy engine, and the API layer.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field
import time


class Priority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"


class AgentStatus(str, Enum):
    IDLE = "idle"
    REQUESTING = "requesting"
    NEGOTIATING = "negotiating"
    ALLOCATED = "allocated"
    SLA_BREACH = "sla_breach"


class ResourcePool(BaseModel):
    total_cpu: int = 128
    total_gpu: int = 32
    total_memory_gb: int = 1024
    total_network_mbps: int = 10000

    cpu_available: int = 128
    gpu_available: int = 32
    memory_available_gb: int = 1024
    network_available_mbps: int = 10000

    @property
    def cpu_utilization_pct(self) -> float:
        return ((self.total_cpu - self.cpu_available) / self.total_cpu) * 100

    @property
    def gpu_utilization_pct(self) -> float:
        return ((self.total_gpu - self.gpu_available) / self.total_gpu) * 100

    @property
    def memory_utilization_pct(self) -> float:
        return ((self.total_memory_gb - self.memory_available_gb) / self.total_memory_gb) * 100

    def to_dict(self) -> dict:
        return {
            "total_cpu": self.total_cpu,
            "total_gpu": self.total_gpu,
            "total_memory_gb": self.total_memory_gb,
            "cpu_available": self.cpu_available,
            "gpu_available": self.gpu_available,
            "memory_available_gb": self.memory_available_gb,
            "cpu_utilization_pct": round(self.cpu_utilization_pct, 1),
            "gpu_utilization_pct": round(self.gpu_utilization_pct, 1),
            "memory_utilization_pct": round(self.memory_utilization_pct, 1),
        }


class ResourceRequest(BaseModel):
    agent_id: str
    agent_type: str
    priority: Priority
    cpu: int = 0
    gpu: int = 0
    memory_gb: int = 0
    network_mbps: int = 0
    bid_price: float = 0.0
    justification: str = ""
    can_defer: bool = False
    sla_requirement: str = ""
    urgency: str = "NORMAL"
    tick: int = 0


class ResourceAllocation(BaseModel):
    agent_id: str
    cpu: int = 0
    gpu: int = 0
    memory_gb: int = 0
    network_mbps: int = 0
    satisfaction_pct: float = 0.0
    is_full_allocation: bool = False
    cost: float = 0.0


class NegotiationMessage(BaseModel):
    tick: int
    agent_id: str
    message_type: str  # REQUEST | PROPOSAL | COUNTER | ACCEPT | REJECT | FINAL
    content: str
    data: dict = Field(default_factory=dict)
    timestamp: float = Field(default_factory=time.time)


class AgentSnapshot(BaseModel):
    agent_id: str
    agent_type: str
    priority: Priority
    status: AgentStatus
    requested: dict = Field(default_factory=dict)
    allocated: dict = Field(default_factory=dict)
    satisfaction_pct: float = 0.0
    bid_multiplier: float = 1.0
    sla_breaches: int = 0
    cost_this_tick: float = 0.0


class SimulationState(BaseModel):
    tick: int = 0
    max_ticks: int = 30
    is_running: bool = False
    is_paused: bool = False

    # Economy
    budget_total: float = 500.0
    budget_remaining: float = 500.0
    budget_spent_total: float = 0.0
    cost_per_tick: float = 0.0

    # Resource pool
    resource_pool: ResourcePool = Field(default_factory=ResourcePool)

    # Metrics
    overall_efficiency_pct: float = 0.0
    total_sla_breaches: int = 0
    total_negotiations: int = 0
    total_disputes_resolved: int = 0

    # Agent snapshots
    agents: dict[str, AgentSnapshot] = Field(default_factory=dict)

    # Recent events (for dashboard feed)
    recent_events: list[dict] = Field(default_factory=list)

    # History for charts
    history: list[dict] = Field(default_factory=list)

    def to_broadcast_dict(self) -> dict:
        """Serialized for WebSocket broadcast to dashboard."""
        return {
            "tick": self.tick,
            "max_ticks": self.max_ticks,
            "is_running": self.is_running,
            "is_paused": self.is_paused,
            "budget_total": self.budget_total,
            "budget_remaining": round(self.budget_remaining, 2),
            "budget_spent_total": round(self.budget_spent_total, 2),
            "cost_per_tick": round(self.cost_per_tick, 2),
            "resource_pool": self.resource_pool.to_dict(),
            "overall_efficiency_pct": round(self.overall_efficiency_pct, 1),
            "total_sla_breaches": self.total_sla_breaches,
            "total_negotiations": self.total_negotiations,
            "total_disputes_resolved": self.total_disputes_resolved,
            "agents": {k: v.model_dump() for k, v in self.agents.items()},
            "recent_events": self.recent_events[-20:],   # last 20 events for feed
            "history": self.history[-50:],               # last 50 ticks for charts
        }
