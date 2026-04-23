"""
Simulation Engine — The heartbeat of ARCHON.

Orchestrates the full tick-based simulation loop:
  Tick N:
    1. Reset resources for new tick
    2. Service agents request resources (via resource_request skill)
    3. Cost Controller analyzes total requests vs budget (budget_analysis skill)
    4. Reliability Agent flags SLA risks (sla_assessment skill)
    5. Resource Allocator proposes initial allocation (allocation_proposal skill)
    6. Under-allocated service agents negotiate (negotiation skill)
    7. Mediator renders final binding allocation (mediation_decision skill)
    8. Economy engine settles costs, penalties, and budget
    9. All agents learn from outcome (strategy_update skill)
    10. State broadcast to WebSocket clients
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Optional

from .config import config
from .models import (
    AgentSnapshot, AgentStatus, Priority, ResourcePool, SimulationState
)
from .economy_engine import EconomyEngine
from .communication_layer import CommunicationLayer

logger = logging.getLogger(__name__)


class SimulationEngine:
    """
    Top-level simulation orchestrator.
    The API layer starts/stops/pauses this engine.
    """

    def __init__(
        self,
        agents: list,
        economy_engine: EconomyEngine,
        comm_layer: CommunicationLayer,
        broadcast_fn,          # async callback: (state_dict) -> None
    ):
        self.agents = agents
        self.economy = economy_engine
        self.comm = comm_layer
        self.broadcast_fn = broadcast_fn

        self.state = self._build_initial_state()
        self._running = False
        self._paused = False
        self._task: Optional[asyncio.Task] = None

    def _build_initial_state(self) -> SimulationState:
        pool = ResourcePool(
            total_cpu=config.total_cpu,
            total_gpu=config.total_gpu,
            total_memory_gb=config.total_memory_gb,
            total_network_mbps=config.total_network_mbps,
            cpu_available=config.total_cpu,
            gpu_available=config.total_gpu,
            memory_available_gb=config.total_memory_gb,
            network_available_mbps=config.total_network_mbps,
        )
        return SimulationState(
            tick=0,
            max_ticks=config.max_ticks,
            budget_total=config.budget_per_tick * config.max_ticks,
            budget_remaining=config.budget_per_tick * config.max_ticks,
            resource_pool=pool,
        )

    async def start(self) -> None:
        if self._running:
            logger.warning("Simulation already running")
            return
        self._running = True
        self._paused = False
        self.state.is_running = True
        self.state.is_paused = False
        logger.info("🚀 ARCHON simulation starting")
        self._task = asyncio.create_task(self._run_loop())

    async def pause(self) -> None:
        self._paused = True
        self.state.is_paused = True
        logger.info("⏸  Simulation paused")

    async def resume(self) -> None:
        self._paused = False
        self.state.is_paused = False
        logger.info("▶️  Simulation resumed")

    async def stop(self) -> None:
        self._running = False
        self.state.is_running = False
        if self._task:
            self._task.cancel()
        logger.info("⏹  Simulation stopped")

    async def reset(self) -> None:
        await self.stop()
        self.state = self._build_initial_state()
        self.comm.clear()
        for agent in self.agents:
            agent.reset()
        logger.info("🔄 Simulation reset")
        await self.broadcast_fn(self.state.to_broadcast_dict())

    def get_state(self) -> dict:
        return self.state.to_broadcast_dict()

    async def _run_loop(self) -> None:
        """Main simulation loop — runs until max_ticks or stopped."""
        while self._running and self.state.tick < self.state.max_ticks:
            if self._paused:
                await asyncio.sleep(0.1)
                continue

            tick_start = time.monotonic()
            await self._run_tick(self.state.tick)
            self.state.tick += 1

            elapsed = time.monotonic() - tick_start
            sleep_time = max(0, config.effective_tick_interval - elapsed)
            await asyncio.sleep(sleep_time)

        self._running = False
        self.state.is_running = False
        logger.info(f"✅ Simulation complete after {self.state.tick} ticks")
        await self.broadcast_fn(self.state.to_broadcast_dict())

    async def _run_tick(self, tick: int) -> None:
        """Execute a single simulation tick."""
        logger.info(f"\n{'═' * 60}")
        logger.info(f"  TICK {tick}")
        logger.info(f"{'═' * 60}")

        # ── Initialize agent snapshots in state ──────────────────────────────
        for agent in self.agents:
            if agent.agent_id not in self.state.agents:
                self.state.agents[agent.agent_id] = AgentSnapshot(
                    agent_id=agent.agent_id,
                    agent_type=agent.agent_type,
                    priority=agent.priority,
                    status=AgentStatus.IDLE,
                )
            self.state.agents[agent.agent_id].status = AgentStatus.REQUESTING

        # ── Reset resources for this tick ────────────────────────────────────
        self.state = self.economy.reset_tick_resources(self.state)

        # ── Step 1: Service agents request resources ──────────────────────────
        service_agents = [a for a in self.agents if a.role == "service"]
        requests_raw = []
        for agent in service_agents:
            req = await agent.request_resources(self.state, tick)
            requests_raw.append(req)
            await self.comm.broadcast_event(
                tick, agent.agent_id, "REQUEST",
                f"Requesting {req.get('resource_request', {}).get('cpu', '?')} CPU, "
                f"{req.get('resource_request', {}).get('gpu', '?')} GPU — "
                f"bid ${req.get('bid_price', 0):.0f}",
                req,
            )

        # ── Step 2: Cost Controller reviews budget ────────────────────────────
        cost_controller = next((a for a in self.agents if a.role == "cost_controller"), None)
        budget_result = {}
        if cost_controller:
            total_cost = sum(r.get("bid_price", 0) for r in requests_raw)
            budget_result = await cost_controller.analyze_budget(
                self.state, tick, requests_raw, total_cost
            )
            await self.comm.broadcast_event(
                tick, cost_controller.agent_id, "BUDGET",
                f"Budget verdict: {budget_result.get('verdict', '?')} — "
                f"${total_cost:.0f} requested vs ${self.state.budget_remaining:.0f} remaining",
            )

        # ── Step 3: Reliability Agent flags SLA risks ─────────────────────────
        reliability_agent = next((a for a in self.agents if a.role == "reliability"), None)
        sla_result = {}
        if reliability_agent:
            sla_result = await reliability_agent.assess_sla(
                self.state, tick, requests_raw
            )
            at_risk_count = len(sla_result.get("at_risk_services", []))
            if at_risk_count > 0:
                await self.comm.broadcast_event(
                    tick, reliability_agent.agent_id, "SLA_WARNING",
                    f"⚠️  {at_risk_count} service(s) at SLA risk — override may apply",
                )

        # ── Step 4: Resource Allocator proposes allocation ────────────────────
        allocator = next((a for a in self.agents if a.role == "allocator"), None)
        proposal = {}
        if allocator:
            proposal = await allocator.propose_allocation(
                self.state, tick, requests_raw, budget_result, sla_result
            )
            await self.comm.broadcast_event(
                tick, allocator.agent_id, "PROPOSAL",
                f"Initial allocation proposed — efficiency {proposal.get('overall_efficiency_pct', 0):.0f}%",
            )

        # ── Step 5: Under-allocated agents negotiate ──────────────────────────
        negotiations = []
        self.state.total_negotiations += len(service_agents)

        for agent in service_agents:
            self.state.agents[agent.agent_id].status = AgentStatus.NEGOTIATING
            agent_alloc = proposal.get("allocations", {}).get(agent.agent_id, {})
            orig_req = next(
                (r.get("resource_request", {}) for r in requests_raw if r.get("agent_id") == agent.agent_id),
                {}
            )
            neg = await agent.negotiate(self.state, tick, orig_req, agent_alloc)
            neg["agent_id"] = agent.agent_id
            negotiations.append(neg)

            decision = neg.get("decision", "ACCEPT")
            await self.comm.broadcast_event(
                tick, agent.agent_id, "NEGOTIATION",
                f"[{decision}] {neg.get('argument', '')[:80]}",
            )

        # ── Step 6: Mediator renders final decision ───────────────────────────
        mediator = next((a for a in self.agents if a.role == "mediator"), None)
        final_allocations = proposal.get("allocations", {})
        if mediator:
            mediation = await mediator.mediate(
                self.state, tick, proposal, negotiations,
                sla_result.get("at_risk_services", []),
                budget_result.get("verdict", "WITHIN_BUDGET"),
                requests_raw,
            )
            final_allocations = mediation.get("final_allocations", final_allocations)
            resolved_count = len(mediation.get("disputes_resolved", []))
            self.state.total_disputes_resolved += resolved_count
            await self.comm.broadcast_event(
                tick, mediator.agent_id, "FINAL_DECISION",
                f"✅ Final allocation binding — {resolved_count} disputes resolved, "
                f"efficiency {mediation.get('overall_satisfaction_pct', 0):.0f}%",
            )

        # ── Step 7: Economy engine settles costs ──────────────────────────────
        self.state = self.economy.settle_tick(self.state, final_allocations, {})

        # ── Step 8: Update agent snapshots with final allocations ─────────────
        for agent_id, alloc in final_allocations.items():
            if agent_id in self.state.agents:
                self.state.agents[agent_id].allocated = alloc
                self.state.agents[agent_id].status = AgentStatus.ALLOCATED

        # ── Step 9: Agents learn from outcome ────────────────────────────────
        for agent in service_agents:
            agent_alloc = final_allocations.get(agent.agent_id, {})
            orig_req = next(
                (r.get("resource_request", {}) for r in requests_raw if r.get("agent_id") == agent.agent_id),
                {}
            )
            await agent.update_strategy(self.state, tick, orig_req, agent_alloc)

        # ── Step 10: Broadcast state to dashboard ────────────────────────────
        state_dict = self.state.to_broadcast_dict()
        state_dict["recent_events"] = self.comm.get_recent_messages(20)
        await self.broadcast_fn(state_dict)

        logger.info(
            f"Tick {tick} done — "
            f"efficiency={self.state.overall_efficiency_pct:.1f}%, "
            f"budget_left=${self.state.budget_remaining:.0f}"
        )
