"""
Claude Client — wraps both the real Anthropic SDK and a sophisticated MockClaudeClient.

Switch via environment variable:
    USE_REAL_CLAUDE=true  → calls api.anthropic.com
    USE_REAL_CLAUDE=false → uses contextually-aware mock (default, no API key needed)

The MockClaudeClient is NOT random. It reads the agent type, personality, system state,
and negotiation history to return realistic, context-appropriate structured responses.
This makes demo runs genuinely impressive without spending a cent.
"""

from __future__ import annotations

import json
import logging
import os
import random
from typing import Any, Optional

logger = logging.getLogger(__name__)


class ClaudeClient:
    """Real Anthropic Claude API client."""

    is_mock = False

    def __init__(self, api_key: str, model: str = "claude-opus-4-6"):
        try:
            import anthropic
            self._client = anthropic.AsyncAnthropic(api_key=api_key)
            self.model = model
        except ImportError:
            raise ImportError("anthropic package not installed. Run: pip install anthropic")

    async def complete(
        self,
        system: str,
        user: str,
        max_tokens: int = 1024,
        context: Any = None,
        skill_name: str = "",
    ) -> str:
        message = await self._client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return message.content[0].text


# ─────────────────────────────────────────────────────────────────────────────
# MOCK CLAUDE CLIENT
# Context-aware mock that simulates realistic Claude reasoning.
# Each skill has its own response generator that reads the actual state.
# ─────────────────────────────────────────────────────────────────────────────

class MockClaudeClient:
    """
    Contextually-aware mock Claude client.
    Returns different responses based on: agent type, personality, system state,
    skill being called, and negotiation history.
    """

    is_mock = True

    def __init__(self):
        self._generators = {
            "resource_request": self._gen_resource_request,
            "budget_analysis": self._gen_budget_analysis,
            "sla_assessment": self._gen_sla_assessment,
            "allocation_proposal": self._gen_allocation_proposal,
            "negotiation": self._gen_negotiation,
            "mediation_decision": self._gen_mediation_decision,
            "strategy_update": self._gen_strategy_update,
            # ── New next-gen skills ──────────────────────────────────────────
            "load_forecast": self._gen_load_forecast,
            "coalition_formation": self._gen_coalition_formation,
            "anomaly_detection": self._gen_anomaly_detection,
            "compliance_check": self._gen_compliance_check,
            "carbon_optimization": self._gen_carbon_optimization,
        }

    async def complete(
        self,
        system: str,
        user: str,
        max_tokens: int = 1024,
        context: Any = None,
        skill_name: str = "",
    ) -> str:
        generator = self._generators.get(skill_name)
        if generator and context:
            return json.dumps(generator(context), indent=2)
        return json.dumps({"reasoning": "mock response", "decision": "APPROVE", "confidence": 0.8})

    # ── Resource Request ──────────────────────────────────────────────────────

    def _gen_resource_request(self, ctx) -> dict:
        agent_type = ctx.agent_type
        personality = ctx.agent_personality
        state = ctx.system_state
        tier = ctx.priority_tier

        budget_remaining_pct = (
            state.get("budget_remaining", 1000) / state.get("budget_total", 1000)
        ) * 100

        # Base resource demands by agent type
        demands = {
            "fraud_detection": {"cpu": 12, "gpu": 4, "memory_gb": 64, "network_mbps": 500},
            "payments_api":    {"cpu": 8,  "gpu": 0, "memory_gb": 32, "network_mbps": 1000},
            "analytics":       {"cpu": 32, "gpu": 8, "memory_gb": 256,"network_mbps": 200},
            "ml_training":     {"cpu": 16, "gpu": 16,"memory_gb": 512,"network_mbps": 100},
        }.get(agent_type, {"cpu": 8, "gpu": 2, "memory_gb": 32, "network_mbps": 200})

        # Personality modifier
        if personality == "aggressive":
            demands = {k: int(v * 1.3) for k, v in demands.items()}
            urgency = "HIGH"
            justification_extra = "We consistently require headroom for traffic spikes."
        elif personality == "conservative":
            demands = {k: int(v * 0.85) for k, v in demands.items()}
            urgency = "NORMAL"
            justification_extra = "We have optimized our requirements to be efficient."
        else:
            urgency = "NORMAL"
            justification_extra = "Requirements are baseline for current load."

        # SLA arguments by type
        sla_args = {
            "fraud_detection": "P99 latency SLA ≤ 100ms. Any compute reduction risks real-time fraud misses with direct financial loss.",
            "payments_api":    "Payment throughput SLA: 10,000 TPS. Network and CPU must be maintained for zero payment failures.",
            "analytics":       "Batch job SLA: complete within 4-hour window. GPU required for ML feature computation.",
            "ml_training":     "Model retraining cycle: 24h. GPU allocation directly impacts model freshness and prediction accuracy.",
        }.get(agent_type, "Standard service SLA applies.")

        bid_price = demands["cpu"] * 2.5 + demands["gpu"] * 15 + demands["memory_gb"] * 0.5
        if budget_remaining_pct < 30:
            bid_price *= 0.8  # Bid lower when budget is constrained

        return {
            "reasoning": (
                f"As {agent_type.replace('_', ' ').title()}, I am a {tier}-priority service. "
                f"Current system budget remaining: {budget_remaining_pct:.1f}%. "
                f"{sla_args} {justification_extra} "
                f"My personality is {personality}, so I am calibrating my request accordingly."
            ),
            "resource_request": demands,
            "priority": tier,
            "urgency": urgency,
            "sla_requirement": sla_args,
            "bid_price": round(bid_price, 2),
            "justification": f"{agent_type.replace('_', ' ').title()} requires these resources to meet SLA.",
            "can_defer": agent_type in ["analytics", "ml_training"],
            "defer_until_tick": ctx.tick + 3 if agent_type == "analytics" else None,
            "confidence": round(random.uniform(0.78, 0.96), 2),
        }

    # ── Budget Analysis ───────────────────────────────────────────────────────

    def _gen_budget_analysis(self, ctx) -> dict:
        state = ctx.system_state
        payload = ctx.payload

        total_requested_cost = payload.get("total_requested_cost", 500)
        budget_remaining = state.get("budget_remaining", 1000)
        budget_total = state.get("budget_total", 1000)
        pct_remaining = (budget_remaining / budget_total) * 100

        if total_requested_cost > budget_remaining:
            verdict = "OVER_BUDGET"
            cut_pct = min(40, ((total_requested_cost - budget_remaining) / total_requested_cost) * 100)
            action = f"Reduce total allocation by {cut_pct:.0f}%. Defer non-critical batch workloads."
            risk_level = "HIGH"
        elif pct_remaining < 25:
            verdict = "BUDGET_TIGHT"
            cut_pct = 15
            action = "Apply 15% cost reduction across non-critical services. Monitor carefully."
            risk_level = "MEDIUM"
        else:
            verdict = "WITHIN_BUDGET"
            cut_pct = 0
            action = "Budget constraints are satisfied. Proceed with standard allocation."
            risk_level = "LOW"

        return {
            "reasoning": (
                f"Total resource requests cost ${total_requested_cost:.0f}. "
                f"Budget remaining: ${budget_remaining:.0f} ({pct_remaining:.1f}% of ${budget_total:.0f} total). "
                f"Assessment: {verdict}. "
                f"{'Immediate action required.' if risk_level == 'HIGH' else 'Monitoring advised.'}"
            ),
            "verdict": verdict,
            "budget_remaining": budget_remaining,
            "total_requested_cost": total_requested_cost,
            "overage": max(0, total_requested_cost - budget_remaining),
            "recommended_cut_percent": round(cut_pct, 1),
            "action": action,
            "risk_level": risk_level,
            "defer_candidates": ["analytics", "ml_training"],
            "protect_candidates": ["fraud_detection", "payments_api"],
            "confidence": round(random.uniform(0.85, 0.97), 2),
        }

    # ── SLA Assessment ────────────────────────────────────────────────────────

    def _gen_sla_assessment(self, ctx) -> dict:
        state = ctx.system_state
        payload = ctx.payload
        requests = payload.get("requests", [])

        at_risk = []
        protected = []
        warnings = []

        for req in requests:
            agent = req.get("agent_id", "unknown")
            agent_type = req.get("agent_type", "")
            allocated_pct = req.get("allocated_pct", 100)

            if agent_type in ["fraud_detection", "payments_api"] and allocated_pct < 85:
                at_risk.append({
                    "agent": agent,
                    "reason": f"Critical service at {allocated_pct:.0f}% allocation — SLA at risk",
                    "severity": "CRITICAL",
                    "recommended_action": "MUST_PROTECT",
                })
                warnings.append(f"⚠️  {agent}: Only {allocated_pct:.0f}% allocated. SLA breach imminent.")
            elif agent_type in ["analytics", "ml_training"] and allocated_pct < 50:
                at_risk.append({
                    "agent": agent,
                    "reason": f"Batch workload at {allocated_pct:.0f}% allocation — job will miss window",
                    "severity": "WARNING",
                    "recommended_action": "DEFER_OR_PROTECT",
                })
            else:
                protected.append(agent)

        return {
            "reasoning": (
                f"Evaluated {len(requests)} service requests against SLA contracts. "
                f"{len(at_risk)} services are at SLA risk. "
                f"Critical services (fraud_detection, payments_api) have regulatory SLA obligations "
                f"that take precedence over cost optimization."
            ),
            "at_risk_services": at_risk,
            "protected_services": protected,
            "warnings": warnings,
            "override_cost_for_critical": len([r for r in at_risk if r["severity"] == "CRITICAL"]) > 0,
            "total_sla_risk_score": len(at_risk) * 25,
            "recommendation": "PROTECT_CRITICAL_OVERRIDE_BUDGET" if at_risk else "STANDARD_ALLOCATION",
            "confidence": round(random.uniform(0.88, 0.99), 2),
        }

    # ── Allocation Proposal ───────────────────────────────────────────────────

    def _gen_allocation_proposal(self, ctx) -> dict:
        state = ctx.system_state
        payload = ctx.payload
        requests = payload.get("requests", [])
        budget_verdict = payload.get("budget_verdict", "WITHIN_BUDGET")
        sla_override = payload.get("sla_override_cost", False)

        total_cpu = state.get("total_cpu", 128)
        total_gpu = state.get("total_gpu", 32)
        total_memory = state.get("total_memory_gb", 1024)

        allocations = {}
        cpu_used = 0
        gpu_used = 0
        mem_used = 0

        priority_order = ["fraud_detection", "payments_api", "analytics", "ml_training"]

        for req in sorted(requests, key=lambda r: priority_order.index(r.get("agent_type", "ml_training"))
                          if r.get("agent_type") in priority_order else 99):
            agent_id = req.get("agent_id", "unknown")
            agent_type = req.get("agent_type", "")
            asked = req.get("resource_request", {})
            is_critical = agent_type in ["fraud_detection", "payments_api"]

            # Budget pressure cuts non-critical allocations
            cut = 1.0 if is_critical else (0.7 if budget_verdict == "OVER_BUDGET" else 0.85)

            alloc_cpu = min(int(asked.get("cpu", 8) * cut), total_cpu - cpu_used)
            alloc_gpu = min(int(asked.get("gpu", 0) * cut), total_gpu - gpu_used)
            alloc_mem = min(int(asked.get("memory_gb", 32) * cut), total_memory - mem_used)

            cpu_used += alloc_cpu
            gpu_used += alloc_gpu
            mem_used += alloc_mem

            allocations[agent_id] = {
                "cpu": alloc_cpu,
                "gpu": alloc_gpu,
                "memory_gb": alloc_mem,
                "network_mbps": asked.get("network_mbps", 200),
                "satisfaction_pct": round((alloc_cpu / max(asked.get("cpu", 1), 1)) * 100, 1),
                "is_full_allocation": alloc_cpu >= asked.get("cpu", 8),
            }

        overall_efficiency = round(
            sum(a["satisfaction_pct"] for a in allocations.values()) / max(len(allocations), 1), 1
        )

        return {
            "reasoning": (
                f"Proposed allocation using priority-ordered greedy algorithm. "
                f"Critical services (fraud_detection, payments_api) allocated first at 100%. "
                f"Budget verdict was {budget_verdict}; applied {'30%' if budget_verdict == 'OVER_BUDGET' else '15%'} "
                f"cut to non-critical services. "
                f"Overall system efficiency: {overall_efficiency}%."
            ),
            "allocations": allocations,
            "resources_used": {"cpu": cpu_used, "gpu": gpu_used, "memory_gb": mem_used},
            "overall_efficiency_pct": overall_efficiency,
            "budget_verdict": budget_verdict,
            "is_final": False,
            "open_for_negotiation": True,
            "confidence": round(random.uniform(0.80, 0.93), 2),
        }

    # ── Negotiation Counter-Proposal ──────────────────────────────────────────

    def _gen_negotiation(self, ctx) -> dict:
        agent_type = ctx.agent_type
        personality = ctx.agent_personality
        payload = ctx.payload
        state = ctx.system_state

        proposed_alloc = payload.get("proposed_allocation", {})
        original_request = payload.get("original_request", {})

        cpu_ask = original_request.get("cpu", 8)
        cpu_got = proposed_alloc.get("cpu", 0)
        satisfaction = (cpu_got / max(cpu_ask, 1)) * 100

        if satisfaction >= 90:
            decision = "ACCEPT"
            counter = proposed_alloc
            argument = "The proposed allocation meets my minimum requirements. I accept."
        elif personality == "aggressive" and satisfaction < 70:
            decision = "COUNTER"
            counter = {k: int(v * 1.15) for k, v in proposed_alloc.items() if isinstance(v, (int, float))}
            argument = (
                f"The proposed {satisfaction:.0f}% allocation is insufficient for {agent_type.replace('_',' ')}. "
                f"A {cpu_ask}-core request was reduced to {cpu_got} cores, "
                f"placing our SLA at direct risk. I am counter-proposing a 15% increase."
            )
        elif personality == "conservative" or satisfaction >= 75:
            decision = "ACCEPT_WITH_NOTE"
            counter = proposed_alloc
            argument = (
                f"Accepting {satisfaction:.0f}% allocation under protest. "
                f"Flagging that this may impact batch completion times. "
                f"Requesting priority review at next tick."
            )
        else:
            decision = "COUNTER"
            minimum = {k: int(v * 0.9) for k, v in original_request.items() if isinstance(v, (int, float))}
            counter = minimum
            argument = (
                f"Minimum viable allocation for {agent_type.replace('_',' ')} is 90% of original request. "
                f"Below this threshold, service degradation is guaranteed. "
                f"Proposing minimum viable counter-offer."
            )

        bid_adjustment = -10 if satisfaction < 80 else 0
        return {
            "reasoning": (
                f"Agent {ctx.agent_id} ({personality} personality) received {satisfaction:.1f}% of requested resources. "
                f"Analyzing whether to accept or counter-propose. "
                f"Past negotiation memory: {len(ctx.memory_context)} records consulted."
            ),
            "decision": decision,
            "counter_proposal": counter,
            "argument": argument,
            "minimum_acceptable": {k: int(v * 0.8) for k, v in original_request.items() if isinstance(v, (int, float))},
            "bid_adjustment": bid_adjustment,
            "will_escalate": satisfaction < 60 and personality == "aggressive",
            "confidence": round(random.uniform(0.75, 0.92), 2),
        }

    # ── Mediation Decision ────────────────────────────────────────────────────

    def _gen_mediation_decision(self, ctx) -> dict:
        payload = ctx.payload
        proposals = payload.get("allocation_proposal", {})
        negotiations = payload.get("negotiations", [])
        sla_flags = payload.get("sla_flags", [])
        budget_verdict = payload.get("budget_verdict", "WITHIN_BUDGET")

        final_allocations = {}
        disputes_resolved = []
        overrides_applied = []

        # Start from the proposal
        for agent_id, alloc in proposals.items():
            final_allocations[agent_id] = dict(alloc)

        # Apply negotiation results
        for neg in negotiations:
            agent_id = neg.get("agent_id")
            decision = neg.get("decision", "ACCEPT")
            counter = neg.get("counter_proposal", {})
            if agent_id and decision == "COUNTER" and counter:
                # Grant partial counter: midpoint between proposal and counter
                if agent_id in final_allocations:
                    for resource, val in counter.items():
                        if isinstance(val, (int, float)) and resource in final_allocations[agent_id]:
                            current = final_allocations[agent_id][resource]
                            final_allocations[agent_id][resource] = int((current + val) / 2)
                    disputes_resolved.append(f"Granted partial counter-proposal for {agent_id}")

        # SLA overrides always win
        for flag in sla_flags:
            agent = flag.get("agent")
            action = flag.get("recommended_action", "")
            if action == "MUST_PROTECT" and agent in final_allocations:
                # Restore to 95% of original for critical services
                original = payload.get("original_requests", {}).get(agent, {})
                for resource, val in original.items():
                    if isinstance(val, (int, float)):
                        final_allocations[agent][resource] = int(val * 0.95)
                overrides_applied.append(f"SLA override applied for critical service {agent}")

        total_satisfaction = sum(
            a.get("satisfaction_pct", 85) for a in final_allocations.values()
        ) / max(len(final_allocations), 1)

        return {
            "reasoning": (
                f"Mediation complete. Evaluated {len(negotiations)} counter-proposals and "
                f"{len(sla_flags)} SLA flags. "
                f"Disputes resolved: {len(disputes_resolved)}. "
                f"Critical SLA overrides applied: {len(overrides_applied)}. "
                f"Budget constraint: {budget_verdict}. "
                f"Final system satisfaction score: {total_satisfaction:.1f}%."
            ),
            "final_allocations": final_allocations,
            "disputes_resolved": disputes_resolved,
            "overrides_applied": overrides_applied,
            "is_binding": True,
            "overall_satisfaction_pct": round(total_satisfaction, 1),
            "efficiency_score": round(total_satisfaction * 0.9 + (20 if budget_verdict == "WITHIN_BUDGET" else 0), 1),
            "next_tick_recommendation": (
                "Reduce analytics allocation if budget remains tight."
                if budget_verdict == "OVER_BUDGET" else
                "System operating within normal parameters."
            ),
            "confidence": round(random.uniform(0.88, 0.97), 2),
        }

    # ── Strategy Update ───────────────────────────────────────────────────────

    def _gen_strategy_update(self, ctx) -> dict:
        agent_type = ctx.agent_type
        personality = ctx.agent_personality
        payload = ctx.payload
        memory = ctx.memory_context

        final_alloc = payload.get("final_allocation", {})
        original_request = payload.get("original_request", {})
        tick = ctx.tick

        cpu_got = final_alloc.get("cpu", 0)
        cpu_ask = original_request.get("cpu", cpu_got)
        satisfaction = (cpu_got / max(cpu_ask, 1)) * 100

        # Learn from history
        recent_sats = [m.get("satisfaction_pct", 80) for m in memory[-5:]]
        trend = "IMPROVING" if recent_sats and satisfaction > sum(recent_sats) / len(recent_sats) else "DECLINING"

        if satisfaction < 70 and personality == "aggressive":
            strategy_shift = "INCREASE_BID"
            new_bid_multiplier = 1.2
            reasoning_note = "Consistently under-allocated. Increasing bid aggressiveness."
        elif satisfaction > 90 and personality == "aggressive":
            strategy_shift = "REDUCE_BID"
            new_bid_multiplier = 0.9
            reasoning_note = "Over-bidding detected. Reducing bid to save budget."
        elif trend == "DECLINING":
            strategy_shift = "SHIFT_TO_NEGOTIATION"
            new_bid_multiplier = 1.0
            reasoning_note = "Declining satisfaction trend. Will negotiate more actively next cycle."
        else:
            strategy_shift = "MAINTAIN"
            new_bid_multiplier = 1.0
            reasoning_note = "Performance within acceptable range. Maintaining current strategy."

        return {
            "reasoning": (
                f"Agent {ctx.agent_id} reviewing tick {tick} outcome. "
                f"Satisfaction: {satisfaction:.1f}%. Trend: {trend}. "
                f"Historical context: {len(memory)} past interactions. "
                f"{reasoning_note}"
            ),
            "satisfaction_this_tick": round(satisfaction, 1),
            "trend": trend,
            "strategy_shift": strategy_shift,
            "new_bid_multiplier": new_bid_multiplier,
            "lessons_learned": [
                f"Tick {tick}: Got {satisfaction:.0f}% of request",
                reasoning_note,
            ],
            "memory_entry": {
                "tick": tick,
                "satisfaction_pct": round(satisfaction, 1),
                "strategy": strategy_shift,
                "bid_multiplier": new_bid_multiplier,
            },
            "confidence": round(random.uniform(0.80, 0.95), 2),
        }


    # ── Load Forecast ─────────────────────────────────────────────────────────

    def _gen_load_forecast(self, ctx) -> dict:
        agent_type = ctx.agent_type
        memory = ctx.memory_context
        tick = ctx.tick

        sats = [m.get("satisfaction_pct", 80) for m in memory[-5:]]
        avg_sat = sum(sats) / len(sats) if sats else 80
        trend = "RISING" if avg_sat < 75 else "STABLE" if avg_sat < 90 else "FALLING"
        velocity = round(random.uniform(-3, 3), 2)

        base_cpu = {"fraud_detection": 12, "payments_api": 8, "analytics": 32, "ml_training": 16}.get(agent_type, 10)
        predicted_cpu = int(base_cpu * (1.15 if trend == "RISING" else 0.95 if trend == "FALLING" else 1.0))

        pre_bid = trend == "RISING"
        premium = round(random.uniform(12, 22), 1) if pre_bid else 0.0

        return {
            "reasoning": (
                f"{agent_type} historical satisfaction avg {avg_sat:.1f}% over last {len(sats)} ticks. "
                f"Trend: {trend} (velocity={velocity:+.2f}%/tick). "
                f"Predicted demand for tick {tick + 1}: {predicted_cpu} CPU. "
                f"{'Pre-bid recommended — demand rising.' if pre_bid else 'Normal bidding sufficient.'}"
            ),
            "predicted_demand": {
                "cpu": predicted_cpu,
                "gpu": int({"analytics": 8, "ml_training": 16}.get(agent_type, 0) * (1.1 if trend == "RISING" else 1.0)),
                "memory_gb": int({"analytics": 256, "ml_training": 512, "fraud_detection": 64, "payments_api": 32}.get(agent_type, 64)),
            },
            "trend": trend,
            "trend_velocity": velocity,
            "confidence": round(random.uniform(0.80, 0.95), 2),
            "forecast_horizon_ticks": 3,
            "seasonal_factor": round(random.uniform(0.95, 1.08), 2),
            "anomaly_probability": round(random.uniform(0.02, 0.15), 2),
            "pre_bid_recommendation": pre_bid,
            "pre_bid_premium_pct": premium,
            "risk_factors": [
                "Batch window opens in 2 ticks" if agent_type == "analytics" else "Traffic spike predicted",
                "Budget constraint may tighten",
            ],
        }

    # ── Coalition Formation ───────────────────────────────────────────────────

    def _gen_coalition_formation(self, ctx) -> dict:
        payload = ctx.payload
        partners = payload.get("potential_partners", [])
        own_sat = payload.get("own_allocation_pct", 70)

        should_form = own_sat < 78 and len(partners) >= 1
        benefit = round(random.uniform(18, 35), 1) if should_form else 0

        shapley = {p: round(1 / max(len(partners), 1), 2) for p in partners}
        shapley[ctx.agent_id] = round(1 - sum(shapley.values()), 2)

        return {
            "reasoning": (
                f"{ctx.agent_id} current satisfaction {own_sat:.1f}% — below coalition threshold. "
                f"Potential partners: {partners}. "
                f"{'Coalition viable — combined GPU pool would exceed individual allocations.' if should_form else 'Coalition not beneficial at current satisfaction level.'}"
            ),
            "should_form_coalition": should_form,
            "coalition_members": [ctx.agent_id] + partners if should_form else [],
            "combined_request": {
                "cpu": 48 if should_form else 0,
                "gpu": 24 if should_form else 0,
                "memory_gb": 768 if should_form else 0,
            },
            "individual_benefit_pct": own_sat,
            "coalition_benefit_pct": min(own_sat + benefit, 95),
            "shapley_values": shapley,
            "coalition_stability": "STABLE" if benefit > 20 else "UNSTABLE",
            "duration_ticks": 3,
            "exit_conditions": [
                "Either member satisfaction exceeds 90%",
                "Budget drops below 20% of total",
                "SLA breach by coalition member",
            ],
            "confidence": round(random.uniform(0.78, 0.92), 2),
        }

    # ── Anomaly Detection ─────────────────────────────────────────────────────

    def _gen_anomaly_detection(self, ctx) -> dict:
        payload = ctx.payload
        bids = payload.get("current_bids", [])
        tick = ctx.tick

        anomaly_chance = 0.18  # 18% chance per tick
        detected = random.random() < anomaly_chance

        if detected:
            probe_type = payload.get("probe_type", "BID_INFLATION")
            risk_score = round(random.uniform(45, 78), 1)
            affected = [b["agent_id"] for b in bids[:1]] if bids else ["analytics"]
            return {
                "reasoning": (
                    f"Anomaly scan at tick {tick}: {probe_type} pattern detected. "
                    f"Agent bid variance exceeded 2σ baseline. "
                    f"Affected: {affected}. Risk score: {risk_score:.0f}/100."
                ),
                "anomalies_detected": True,
                "anomaly_list": [{"type": probe_type, "agent": affected[0] if affected else "unknown",
                                   "severity": "MEDIUM", "evidence": f"Bid {risk_score:.0f}% above baseline"}],
                "risk_score": risk_score,
                "risk_level": "HIGH" if risk_score > 65 else "MEDIUM",
                "affected_agents": affected,
                "pattern_type": probe_type,
                "countermeasures": [
                    f"Cap {affected[0] if affected else 'agent'} bids at 110% of 3-tick average",
                    "Flag for human review if pattern repeats",
                    "Apply bid rate-limiting for next 2 ticks",
                ],
                "escalate_to_human": risk_score > 70,
                "confidence": round(random.uniform(0.80, 0.93), 2),
            }
        else:
            return {
                "reasoning": f"Tick {tick} anomaly scan: all {len(bids)} bids within normal parameters. No manipulation detected.",
                "anomalies_detected": False,
                "anomaly_list": [],
                "risk_score": round(random.uniform(5, 18), 1),
                "risk_level": "NONE",
                "affected_agents": [],
                "pattern_type": "CLEAN",
                "countermeasures": [],
                "escalate_to_human": False,
                "confidence": round(random.uniform(0.88, 0.97), 2),
            }

    # ── Compliance Check ──────────────────────────────────────────────────────

    def _gen_compliance_check(self, ctx) -> dict:
        import uuid
        payload = ctx.payload
        allocations = payload.get("allocations", {})
        tick = ctx.tick

        violations = []
        warnings = []

        fraud_alloc = allocations.get("fraud_detection", {})
        fraud_sat = fraud_alloc.get("satisfaction_pct", 100)
        if fraud_sat < 80:
            violations.append({
                "framework": "SOC2",
                "control": "CC9.2 Availability",
                "finding": f"fraud_detection at {fraud_sat:.0f}% — below 80% availability threshold",
                "severity": "CRITICAL",
            })

        payments_alloc = allocations.get("payments_api", {})
        if payments_alloc.get("cpu", 0) < 6:
            violations.append({
                "framework": "PCI-DSS",
                "control": "Req 6.4 Secure Systems",
                "finding": "payments_api CPU below minimum for PCI-DSS secure processing",
                "severity": "HIGH",
            })

        ml_alloc = allocations.get("ml_training", {})
        if ml_alloc.get("memory_gb", 0) > 450:
            warnings.append("GDPR Art.32: ml_training memory exceeds recommended limit for production data")

        compliant = len(violations) == 0
        attestation_id = f"ATT-{tick:03d}-{str(uuid.uuid4())[:6].upper()}"

        return {
            "reasoning": (
                f"Compliance validation at tick {tick}: checked {len(allocations)} allocations. "
                f"Frameworks: SOC2, PCI-DSS, GDPR. "
                f"{'✅ Compliant' if compliant else f'❌ {len(violations)} violation(s) found'}."
            ),
            "compliant": compliant,
            "frameworks_checked": ["SOC2 Type II", "PCI-DSS Level 1", "GDPR Art.32", "Internal SLA"],
            "violations": violations,
            "warnings": warnings,
            "attestation_id": attestation_id,
            "risk_level": "NONE" if compliant else ("CRITICAL" if any(v["severity"] == "CRITICAL" for v in violations) else "HIGH"),
            "remediation_steps": [v["finding"] for v in violations],
            "block_allocation": any(v["severity"] == "CRITICAL" for v in violations),
            "audit_log_entry": {
                "tick": tick,
                "attestation_id": attestation_id,
                "compliant": compliant,
                "timestamp": tick * 2.0,
            },
            "confidence": round(random.uniform(0.92, 0.99), 2),
        }

    # ── Carbon Optimization ───────────────────────────────────────────────────

    def _gen_carbon_optimization(self, ctx) -> dict:
        payload = ctx.payload
        allocations = payload.get("allocations", {})
        region = payload.get("cloud_region", "us-east-1")
        tick = ctx.tick

        CARBON_INTENSITY = {
            "us-east-1": 385, "us-west-2": 95,
            "eu-west-1": 215, "ap-southeast-1": 410,
        }
        intensity = CARBON_INTENSITY.get(region, 350)

        total_cpu = sum(a.get("cpu", 0) for a in allocations.values())
        total_gpu = sum(a.get("gpu", 0) for a in allocations.values())
        total_mem = sum(a.get("memory_gb", 0) for a in allocations.values())

        kwh_per_tick = (total_cpu * 0.15 + total_gpu * 0.3 + total_mem * 0.001) / 60
        co2e = round(kwh_per_tick * intensity, 2)

        green_kwh = kwh_per_tick
        green_co2e = round(green_kwh * CARBON_INTENSITY["us-west-2"], 2)
        savings_pct = round((1 - green_co2e / max(co2e, 0.01)) * 100, 1)

        esg_rating = "A" if co2e < 50 else "B" if co2e < 150 else "C" if co2e < 300 else "D"

        return {
            "reasoning": (
                f"Carbon footprint at tick {tick} in {region} "
                f"({intensity} gCO2eq/kWh): "
                f"CPU={total_cpu} cores × 0.15kWh + GPU={total_gpu} × 0.30kWh = "
                f"{kwh_per_tick:.3f} kWh → {co2e:.1f}g CO2e. "
                f"Green alternative (us-west-2): {green_co2e:.1f}g CO2e "
                f"({savings_pct:.0f}% reduction)."
            ),
            "carbon_score": round(100 - min(co2e / 5, 100), 1),
            "co2e_grams_per_tick": co2e,
            "green_alternative": {
                "region": "us-west-2",
                "co2e_grams": green_co2e,
                "carbon_intensity": 95,
            },
            "green_savings_pct": savings_pct,
            "recommend_time_shift": co2e > 200,
            "optimal_window_tick": tick + 4,
            "recommendation": (
                f"{'⚡ Shift deferrable workloads (analytics, ml_training) to us-west-2 (Oregon) for ' + str(savings_pct) + '% CO2e reduction' if co2e > 150 else '✅ Carbon footprint within acceptable range'}"
            ),
            "scope2_emissions_breakdown": {
                agent_id: round((a.get("cpu", 0) * 0.15 + a.get("gpu", 0) * 0.3) / 60 * intensity, 2)
                for agent_id, a in allocations.items()
            },
            "esg_rating": esg_rating,
            "confidence": round(random.uniform(0.88, 0.97), 2),
        }


def get_claude_client() -> MockClaudeClient | ClaudeClient:
    """Factory function — returns real or mock client based on env."""
    use_real = os.getenv("USE_REAL_CLAUDE", "false").lower() == "true"
    if use_real:
        api_key = os.getenv("ANTHROPIC_API_KEY", "")
        if not api_key:
            raise ValueError("USE_REAL_CLAUDE=true but ANTHROPIC_API_KEY is not set.")
        model = os.getenv("CLAUDE_MODEL", "claude-opus-4-6")
        logger.info(f"Using REAL Claude client (model: {model})")
        return ClaudeClient(api_key=api_key, model=model)
    else:
        logger.info("Using MOCK Claude client (no API key required)")
        return MockClaudeClient()
