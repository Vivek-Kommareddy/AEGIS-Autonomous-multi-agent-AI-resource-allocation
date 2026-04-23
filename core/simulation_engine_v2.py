"""
Simulation Engine v2 — Extended tick loop with all next-gen components.

New tick pipeline (extends v1):
  0. Digital Twin predicts next tick outcome
  1. Predictor Agent forecasts demand (multi-turn Claude)
  2. Service agents request resources (pre-bid premium applied from forecast)
  3. Cost Controller reviews budget (budget_analysis skill)
  4. Reliability Agent flags SLA risks (sla_assessment skill)
  5. Resource Allocator proposes allocation
  6. Red Team Agent runs adversarial probe (anomaly_detection skill)
  7. Coalition Broker evaluates coalitions (coalition_formation skill)
  8. Service agents negotiate
  9. Mediator renders binding decision
  10. Compliance Agent validates (compliance_check skill)
  11. Economy engine settles
  12. Multi-Cloud Engine arbitrages placement
  13. Sustainability Agent assesses carbon (carbon_optimization skill)
  14. Digital Twin validates prediction vs actual
  15. Agents update strategy (strategy_update skill with vector memory)
  16. Stream all events to Kafka-style bus
  17. Broadcast to WebSocket dashboard
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Optional

from .config import config
from .models import AgentSnapshot, AgentStatus, Priority, ResourcePool, SimulationState
from .economy_engine import EconomyEngine
from .communication_layer import CommunicationLayer
from .multicloud_engine import MultiCloudEngine
from .digital_twin import DigitalTwin, WhatIfScenario
from .streaming_layer import ARCHONStreamBus, Topics

logger = logging.getLogger(__name__)


class SimulationEngineV2:
    """
    Next-generation simulation engine with 13+ components per tick.
    """

    def __init__(
        self,
        agents: list,
        economy_engine: EconomyEngine,
        comm_layer: CommunicationLayer,
        multicloud_engine: MultiCloudEngine,
        digital_twin: DigitalTwin,
        stream_bus: ARCHONStreamBus,
        broadcast_fn,
    ):
        self.agents = agents
        self.economy = economy_engine
        self.comm = comm_layer
        self.multicloud = multicloud_engine
        self.twin = digital_twin
        self.stream = stream_bus
        self.broadcast_fn = broadcast_fn

        self.state = self._build_initial_state()
        self._running = False
        self._paused = False
        self._task: Optional[asyncio.Task] = None

        # Register stream consumers for logging
        async def log_alerts(event):
            logger.warning(f"[Stream:ALERT] {event.payload.get('message','')}")
        stream_bus.subscribe(Topics.SYSTEM_ALERTS, log_alerts)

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
            return
        self._running = True
        self._paused = False
        self.state.is_running = True
        logger.info("🚀 ARCHON v2 simulation starting")

        # Pre-run a what-if scenario in the digital twin
        self.twin.run_what_if(
            WhatIfScenario("budget_crunch_50pct", budget_multiplier=0.5,
                           description="What if budget drops by 50%?"),
            base_state=self.state.to_broadcast_dict(),
            requests=[],
        )
        self._task = asyncio.create_task(self._run_loop())

    async def pause(self) -> None:
        self._paused = True
        self.state.is_paused = True

    async def resume(self) -> None:
        self._paused = False
        self.state.is_paused = False

    async def stop(self) -> None:
        self._running = False
        self.state.is_running = False
        if self._task:
            self._task.cancel()

    async def reset(self) -> None:
        await self.stop()
        self.state = self._build_initial_state()
        self.comm.clear()
        for agent in self.agents:
            agent.reset()
        await self.broadcast_fn(self.state.to_broadcast_dict())

    def get_state(self) -> dict:
        state_dict = self.state.to_broadcast_dict()
        state_dict["digital_twin"] = self.twin.get_summary()
        state_dict["multicloud"] = self.multicloud.get_system_summary(self.state.tick)
        state_dict["stream_metrics"] = self.stream.get_metrics()
        return state_dict

    async def _run_loop(self) -> None:
        while self._running and self.state.tick < self.state.max_ticks:
            if self._paused:
                await asyncio.sleep(0.1)
                continue
            t0 = time.monotonic()
            await self._run_tick(self.state.tick)
            self.state.tick += 1
            elapsed = time.monotonic() - t0
            await asyncio.sleep(max(0, config.effective_tick_interval - elapsed))

        self._running = False
        self.state.is_running = False
        logger.info(f"✅ ARCHON v2 simulation complete — {self.state.tick} ticks")
        await self.broadcast_fn(self.get_state())

    async def _run_tick(self, tick: int) -> None:
        logger.info(f"\n{'═'*64}\n  TICK {tick} — ARCHON v2\n{'═'*64}")

        # ── 0. Initialize agent snapshots ────────────────────────────────────
        for agent in self.agents:
            if agent.agent_id not in self.state.agents:
                self.state.agents[agent.agent_id] = AgentSnapshot(
                    agent_id=agent.agent_id,
                    agent_type=agent.agent_type,
                    priority=agent.priority,
                    status=AgentStatus.IDLE,
                )

        # ── Reset resource pool ──────────────────────────────────────────────
        self.state = self.economy.reset_tick_resources(self.state)

        service_agents = [a for a in self.agents if a.role == "service"]
        service_ids = [a.agent_id for a in service_agents]

        # ── 1. Digital Twin prediction ───────────────────────────────────────
        twin_pred = self.twin.predict_next_tick(
            current_state=self.state.to_broadcast_dict(),
            current_requests=[],
            budget_verdict="WITHIN_BUDGET",
            tick=tick,
        )
        await self.stream.publish(Topics.TWIN_PREDICTIONS, "twin", {
            "predicted_efficiency": twin_pred.predicted_efficiency,
            "predicted_sla_breaches": twin_pred.predicted_sla_breaches,
            "confidence": twin_pred.confidence,
        }, tick=tick)
        await self.comm.broadcast_event(tick, "predictor", "TWIN",
            f"🔮 Predicting tick {tick+1}: eff={twin_pred.predicted_efficiency:.0f}%, "
            f"SLA_risk={twin_pred.predicted_sla_breaches}")

        # ── 2. Predictor Agent: load forecasting ─────────────────────────────
        predictor = next((a for a in self.agents if a.role == "predictor"), None)
        forecasts = {}
        pre_bid_premiums = {}
        if predictor:
            forecasts = await predictor.forecast_all(self.state, tick, service_ids)
            pre_bid_premiums = await predictor.get_pre_bid_premiums(forecasts)
            if pre_bid_premiums:
                await self.comm.broadcast_event(tick, "predictor", "REQUEST",
                    f"📈 Pre-bid alerts: {list(pre_bid_premiums.keys())} "
                    f"— demand RISING, premium up to {max(pre_bid_premiums.values(), default=0):.0f}%")

        # ── 3. Service agents request resources ──────────────────────────────
        requests_raw = []
        for agent in service_agents:
            self.state.agents[agent.agent_id].status = AgentStatus.REQUESTING
            req = await agent.request_resources(self.state, tick)
            # Apply pre-bid premium from forecast
            premium = pre_bid_premiums.get(agent.agent_id, 0)
            if premium > 0:
                req["bid_price"] = req.get("bid_price", 0) * (1 + premium / 100)
                req["pre_bid_premium_applied"] = premium
            requests_raw.append(req)
            await self.stream.publish(Topics.RESOURCE_REQUESTS, agent.agent_id, req, tick=tick)
            await self.comm.broadcast_event(tick, agent.agent_id, "REQUEST",
                f"Requesting {req.get('resource_request',{}).get('cpu','?')} CPU, "
                f"{req.get('resource_request',{}).get('gpu','?')} GPU — "
                f"bid ${req.get('bid_price',0):.0f}"
                f"{f' (+{premium:.0f}% pre-bid)' if premium else ''}")

        # ── 4. Cost Controller: budget analysis ───────────────────────────────
        cost_ctrl = next((a for a in self.agents if a.role == "cost_controller"), None)
        budget_result = {}
        if cost_ctrl:
            total_cost = sum(r.get("bid_price", 0) for r in requests_raw)
            budget_result = await cost_ctrl.analyze_budget(self.state, tick, requests_raw, total_cost)
            await self.stream.publish(Topics.ALLOCATION_PROPOSALS, "cost_controller",
                                      budget_result, tick=tick)
            await self.comm.broadcast_event(tick, "cost_controller", "BUDGET",
                f"Budget: {budget_result.get('verdict','?')} — "
                f"${total_cost:.0f} requested / ${self.state.budget_remaining:.0f} remaining")

        # ── 5. Reliability Agent: SLA assessment ─────────────────────────────
        rel_agent = next((a for a in self.agents if a.role == "reliability"), None)
        sla_result = {}
        if rel_agent:
            sla_result = await rel_agent.assess_sla(self.state, tick, requests_raw)
            at_risk = len(sla_result.get("at_risk_services", []))
            if at_risk:
                await self.stream.publish_alert(
                    f"{at_risk} service(s) at SLA risk", "HIGH", tick, "reliability_agent"
                )
                await self.comm.broadcast_event(tick, "reliability_agent", "SLA_WARNING",
                    f"⚠️  {at_risk} service(s) at SLA risk — override may apply")

        # ── 6. Allocator: initial proposal ───────────────────────────────────
        allocator = next((a for a in self.agents if a.role == "allocator"), None)
        proposal = {}
        if allocator:
            proposal = await allocator.propose_allocation(
                self.state, tick, requests_raw, budget_result, sla_result
            )
            await self.stream.publish(Topics.ALLOCATION_PROPOSALS, "resource_allocator",
                                      proposal, tick=tick)
            await self.comm.broadcast_event(tick, "resource_allocator", "PROPOSAL",
                f"Allocation proposed — eff {proposal.get('overall_efficiency_pct',0):.0f}%")

        # ── 7. Red Team: adversarial probe ───────────────────────────────────
        red_team = next((a for a in self.agents if a.role == "red_team"), None)
        red_result = {}
        if red_team:
            red_result = await red_team.run_probe_cycle(self.state, tick, requests_raw)
            await self.stream.publish(Topics.ANOMALIES, "red_team", red_result, tick=tick)
            if red_result.get("anomalies_found"):
                await self.stream.publish_alert(
                    f"🚨 Anomaly: {red_result.get('risk_level')} risk — "
                    f"{red_result.get('probe_type')}", "CRITICAL", tick, "red_team"
                )
                await self.comm.broadcast_event(tick, "red_team", "ANOMALY",
                    f"🚨 {red_result.get('probe_type')} anomaly — risk {red_result.get('risk_level')} "
                    f"on {red_result.get('affected_agents',[])} — "
                    f"{red_result.get('countermeasures',[''])[0] if red_result.get('countermeasures') else ''}")
            else:
                await self.comm.broadcast_event(tick, "red_team", "ANOMALY",
                    f"✅ Security probe clean — risk score {red_result.get('risk_score',0):.0f}/100")

        # ── 8. Coalition Broker: evaluate coalitions ──────────────────────────
        coalition_broker = next((a for a in self.agents if a.role == "coalition_broker"), None)
        if coalition_broker and tick > 2:
            coalition_broker.expire_coalitions(tick)
            sats = {a.agent_id: self.state.agents.get(a.agent_id, AgentSnapshot(
                agent_id=a.agent_id, agent_type=a.agent_type,
                priority=a.priority, status=AgentStatus.IDLE)).satisfaction_pct
                for a in service_agents}
            coal_result = await coalition_broker.evaluate_coalitions(self.state, tick, sats)
            if coal_result.get("coalition_proposed"):
                coalition = coal_result.get("coalition", {})
                await self.stream.publish(Topics.COALITION_EVENTS, "coalition_broker",
                                          coal_result, tick=tick)
                await self.comm.broadcast_event(tick, "coalition_broker", "COALITION",
                    f"🤝 Coalition {coalition.get('id','?')} formed: "
                    f"{coalition.get('members',[])} — "
                    f"+{coalition.get('benefit_pct',0):.0f}% benefit")

        # ── 9. Negotiations ──────────────────────────────────────────────────
        negotiations = []
        self.state.total_negotiations += len(service_agents)
        for agent in service_agents:
            self.state.agents[agent.agent_id].status = AgentStatus.NEGOTIATING
            agent_alloc = proposal.get("allocations", {}).get(agent.agent_id, {})
            orig_req = next((r.get("resource_request", {}) for r in requests_raw
                             if r.get("agent_id") == agent.agent_id), {})
            neg = await agent.negotiate(self.state, tick, orig_req, agent_alloc)
            neg["agent_id"] = agent.agent_id
            negotiations.append(neg)
            await self.stream.publish(Topics.NEGOTIATIONS, agent.agent_id, neg, tick=tick)
            await self.comm.broadcast_event(tick, agent.agent_id, "NEGOTIATION",
                f"[{neg.get('decision','?')}] {str(neg.get('argument',''))[:90]}")

        # ── 10. Mediator: final decision ─────────────────────────────────────
        mediator = next((a for a in self.agents if a.role == "mediator"), None)
        final_allocations = proposal.get("allocations", {})
        if mediator:
            med = await mediator.mediate(
                self.state, tick, proposal, negotiations,
                sla_result.get("at_risk_services", []),
                budget_result.get("verdict", "WITHIN_BUDGET"),
                requests_raw,
            )
            final_allocations = med.get("final_allocations", final_allocations)
            self.state.total_disputes_resolved += len(med.get("disputes_resolved", []))
            await self.comm.broadcast_event(tick, "mediator", "FINAL_DECISION",
                f"✅ Final binding — {len(med.get('disputes_resolved',[]))} disputes resolved, "
                f"eff {med.get('overall_satisfaction_pct',0):.0f}%")

        # ── 11. Compliance validation ─────────────────────────────────────────
        compliance_agent = next((a for a in self.agents if a.role == "compliance"), None)
        if compliance_agent:
            agent_type_map = {a.agent_id: a.agent_type for a in service_agents}
            comp_result = await compliance_agent.validate_allocations(
                self.state, tick, final_allocations, agent_type_map
            )
            await self.stream.publish(Topics.COMPLIANCE_EVENTS, "compliance",
                                      comp_result, tick=tick)
            compliant = comp_result.get("compliant", True)
            await self.comm.broadcast_event(tick, "compliance", "COMPLIANCE",
                f"{'✅' if compliant else '❌'} SOC2·PCI·GDPR — "
                f"attestation {comp_result.get('attestation_id','?')} — "
                f"{'Compliant' if compliant else str(len(comp_result.get('violations',[])))+ ' violation(s)'}")
            if not compliant and comp_result.get("block_allocation"):
                await self.stream.publish_alert(
                    f"Compliance BLOCK: {comp_result.get('violations',[])}",
                    "CRITICAL", tick, "compliance"
                )

        # ── 12. Economy settlement ────────────────────────────────────────────
        self.state = self.economy.settle_tick(self.state, final_allocations, {})
        for agent_id, alloc in final_allocations.items():
            if agent_id in self.state.agents:
                self.state.agents[agent_id].allocated = alloc
                self.state.agents[agent_id].status = AgentStatus.ALLOCATED

        # ── 13. Multi-cloud arbitrage ─────────────────────────────────────────
        for req in requests_raw:
            agent_id = req.get("agent_id", "")
            agent_type = req.get("agent_type", "")
            cpu = req.get("resource_request", {}).get("cpu", 0)
            gpu = req.get("resource_request", {}).get("gpu", 0)
            decision = self.multicloud.decide(agent_id, agent_type, cpu, gpu, tick)
            await self.stream.publish(Topics.MULTICLOUD_DECISIONS, agent_id, {
                "cloud": decision.winner.cloud,
                "region": decision.winner.region,
                "savings_pct": decision.savings_vs_baseline_pct,
                "carbon_savings_pct": decision.carbon_savings_pct,
            }, tick=tick)
            if decision.savings_vs_baseline_pct > 8:
                await self.comm.broadcast_event(tick, "resource_allocator", "MULTICLOUD",
                    f"☁ {agent_id} → {decision.winner.cloud.upper()} {decision.winner.region} "
                    f"({decision.savings_vs_baseline_pct:+.0f}% cost, "
                    f"{decision.carbon_savings_pct:+.0f}% carbon)")

        # ── 14. Carbon assessment ─────────────────────────────────────────────
        sustain_agent = next((a for a in self.agents if a.role == "sustainability"), None)
        if sustain_agent:
            carbon_result = await sustain_agent.assess_carbon(self.state, tick, final_allocations)
            await self.stream.publish(Topics.CARBON_METRICS, "sustainability",
                                      carbon_result, tick=tick)
            esg = carbon_result.get("esg_rating", "?")
            co2e = carbon_result.get("co2e_grams_per_tick", 0)
            await self.comm.broadcast_event(tick, "sustainability", "CARBON",
                f"🌿 ESG {esg} — {co2e:.0f}g CO₂e — "
                f"{carbon_result.get('recommendation','')[:60]}")

        # ── 15. Digital Twin: validate prediction ────────────────────────────
        validation = self.twin.validate_actual(
            tick, self.state.overall_efficiency_pct, self.state.budget_remaining
        )
        if validation.get("alert_triggered"):
            await self.stream.publish_alert(
                validation.get("alert_reason", "Twin divergence"), "HIGH", tick, "digital_twin"
            )

        # ── 16. Strategy updates with semantic memory ────────────────────────
        for agent in service_agents:
            agent_alloc = final_allocations.get(agent.agent_id, {})
            orig_req = next((r.get("resource_request", {}) for r in requests_raw
                             if r.get("agent_id") == agent.agent_id), {})
            await agent.update_strategy(self.state, tick, orig_req, agent_alloc)

        # ── 17. Broadcast to dashboard ───────────────────────────────────────
        state_dict = self.get_state()
        state_dict["recent_events"] = self.comm.get_recent_messages(25)
        await self.broadcast_fn(state_dict)

        logger.info(
            f"Tick {tick} complete — "
            f"eff={self.state.overall_efficiency_pct:.1f}%, "
            f"budget=${self.state.budget_remaining:.0f}, "
            f"stream_events={self.stream.get_metrics()['total_events']}"
        )
