"""
Tests for the Claude Skills architecture.
Verifies: skill registration, execution, schema validation, chaining.
"""

import pytest
from tests.conftest import make_context


class TestSkillRegistry:
    def test_registry_has_all_seven_skills(self, skill_registry):
        skills = skill_registry.list_all()
        names = [s["name"] for s in skills]
        assert "resource_request" in names
        assert "budget_analysis" in names
        assert "sla_assessment" in names
        assert "allocation_proposal" in names
        assert "negotiation" in names
        assert "mediation_decision" in names
        assert "strategy_update" in names

    def test_get_skill_by_name(self, skill_registry):
        skill = skill_registry.get("negotiation")
        assert skill.name == "negotiation"
        assert skill.version == "1.0.0"

    def test_get_unknown_skill_raises(self, skill_registry):
        with pytest.raises(KeyError, match="not found"):
            skill_registry.get("nonexistent_skill")

    def test_all_skills_have_descriptions(self, skill_registry):
        for skill in skill_registry.list_all():
            assert len(skill["description"]) > 10, f"Skill {skill['name']} has no description"


@pytest.mark.asyncio
class TestResourceRequestSkill:
    async def test_returns_valid_resource_request(self, skill_registry):
        ctx = make_context(agent_id="fraud_detection", agent_type="fraud_detection")
        result = await skill_registry.execute("resource_request", ctx)
        assert result.success
        assert "resource_request" in result.output
        assert "bid_price" in result.output
        assert result.output["bid_price"] > 0
        assert "priority" in result.output

    async def test_critical_agent_gets_critical_priority(self, skill_registry):
        ctx = make_context(agent_id="fraud_detection", priority="critical")
        result = await skill_registry.execute("resource_request", ctx)
        assert result.success
        assert result.output["priority"] == "critical"

    async def test_analytics_agent_can_defer(self, skill_registry):
        ctx = make_context(agent_id="analytics", agent_type="analytics",
                           priority="normal", personality="conservative")
        result = await skill_registry.execute("resource_request", ctx)
        assert result.success
        assert "can_defer" in result.output
        # Analytics is deferrable
        assert result.output["can_defer"] is True

    async def test_result_has_latency_info(self, skill_registry):
        ctx = make_context()
        result = await skill_registry.execute("resource_request", ctx)
        assert result.latency_ms >= 0
        assert result.used_mock is True


@pytest.mark.asyncio
class TestBudgetAnalysisSkill:
    async def test_detects_over_budget(self, skill_registry):
        ctx = make_context(
            agent_id="cost_controller",
            agent_type="cost_controller",
            payload={"total_requested_cost": 800, "requests_summary": []},
            budget_remaining=300,
        )
        result = await skill_registry.execute("budget_analysis", ctx)
        assert result.success
        assert result.output["verdict"] == "OVER_BUDGET"
        assert result.output["recommended_cut_percent"] > 0

    async def test_detects_within_budget(self, skill_registry):
        ctx = make_context(
            agent_id="cost_controller",
            payload={"total_requested_cost": 200, "requests_summary": []},
            budget_remaining=2000,
        )
        result = await skill_registry.execute("budget_analysis", ctx)
        assert result.success
        assert result.output["verdict"] == "WITHIN_BUDGET"

    async def test_identifies_defer_candidates(self, skill_registry):
        ctx = make_context(
            agent_id="cost_controller",
            payload={"total_requested_cost": 600, "requests_summary": []},
            budget_remaining=400,
        )
        result = await skill_registry.execute("budget_analysis", ctx)
        assert result.success
        assert "defer_candidates" in result.output
        assert "protect_candidates" in result.output


@pytest.mark.asyncio
class TestNegotiationSkill:
    async def test_accepts_sufficient_allocation(self, skill_registry):
        ctx = make_context(
            agent_id="analytics",
            payload={
                "original_request": {"cpu": 20, "gpu": 4, "memory_gb": 128},
                "proposed_allocation": {"cpu": 19, "gpu": 4, "memory_gb": 128},
            }
        )
        result = await skill_registry.execute("negotiation", ctx)
        assert result.success
        assert result.output["decision"] in ("ACCEPT", "ACCEPT_WITH_NOTE")

    async def test_counters_insufficient_allocation(self, skill_registry):
        ctx = make_context(
            agent_id="payments_api",
            agent_type="payments_api",
            personality="aggressive",
            payload={
                "original_request": {"cpu": 16, "gpu": 0, "memory_gb": 64},
                "proposed_allocation": {"cpu": 8, "gpu": 0, "memory_gb": 32},
            }
        )
        result = await skill_registry.execute("negotiation", ctx)
        assert result.success
        assert result.output["decision"] in ("COUNTER", "ACCEPT_WITH_NOTE", "ESCALATE")

    async def test_counter_includes_argument(self, skill_registry):
        ctx = make_context(
            payload={
                "original_request": {"cpu": 32, "gpu": 8, "memory_gb": 256},
                "proposed_allocation": {"cpu": 10, "gpu": 2, "memory_gb": 64},
            }
        )
        result = await skill_registry.execute("negotiation", ctx)
        assert result.success
        assert len(result.output.get("argument", "")) > 10


@pytest.mark.asyncio
class TestMediationSkill:
    async def test_mediation_is_binding(self, skill_registry):
        ctx = make_context(
            agent_id="mediator",
            payload={
                "allocation_proposal": {
                    "fraud_detection": {"cpu": 12, "gpu": 4, "memory_gb": 64, "satisfaction_pct": 95},
                    "analytics": {"cpu": 20, "gpu": 6, "memory_gb": 180, "satisfaction_pct": 75},
                },
                "negotiations": [],
                "sla_flags": [],
                "budget_verdict": "WITHIN_BUDGET",
                "original_requests": {},
            }
        )
        result = await skill_registry.execute("mediation_decision", ctx)
        assert result.success
        assert result.output["is_binding"] is True
        assert "final_allocations" in result.output
        assert "overall_satisfaction_pct" in result.output

    async def test_mediation_resolves_disputes(self, skill_registry):
        ctx = make_context(
            agent_id="mediator",
            payload={
                "allocation_proposal": {"fraud_detection": {"cpu": 8, "satisfaction_pct": 65}},
                "negotiations": [{"agent_id": "fraud_detection", "decision": "COUNTER",
                                   "counter_proposal": {"cpu": 12}, "argument": "Need 12 CPU for SLA"}],
                "sla_flags": [],
                "budget_verdict": "WITHIN_BUDGET",
                "original_requests": {},
            }
        )
        result = await skill_registry.execute("mediation_decision", ctx)
        assert result.success
        # Should have resolved the dispute
        assert "disputes_resolved" in result.output


@pytest.mark.asyncio
class TestStrategyUpdateSkill:
    async def test_learns_from_poor_outcome(self, skill_registry):
        ctx = make_context(
            payload={
                "original_request": {"cpu": 32},
                "final_allocation": {"cpu": 18},
            }
        )
        result = await skill_registry.execute("strategy_update", ctx)
        assert result.success
        assert result.output["satisfaction_this_tick"] < 70
        assert "trend" in result.output
        assert result.output["new_bid_multiplier"] >= 1.0  # Should increase bid

    async def test_reduces_bid_when_over_allocated(self, skill_registry):
        ctx = make_context(
            agent_type="fraud_detection",
            personality="aggressive",
            payload={
                "original_request": {"cpu": 16},
                "final_allocation": {"cpu": 16},  # Got exactly what asked
            }
        )
        result = await skill_registry.execute("strategy_update", ctx)
        assert result.success
        assert result.output["satisfaction_this_tick"] == pytest.approx(100.0, abs=1.0)

    async def test_memory_entry_is_saved(self, skill_registry):
        ctx = make_context(
            payload={
                "original_request": {"cpu": 10},
                "final_allocation": {"cpu": 9},
            }
        )
        result = await skill_registry.execute("strategy_update", ctx)
        assert result.success
        assert "memory_entry" in result.output
        assert "tick" in result.output["memory_entry"]
        assert "satisfaction_pct" in result.output["memory_entry"]


@pytest.mark.asyncio
class TestSkillChaining:
    async def test_resource_to_negotiation_chain(self, skill_registry):
        ctx = make_context(
            agent_id="analytics",
            agent_type="analytics",
            payload={
                "tick": 1,
                "original_request": {"cpu": 32},
                "proposed_allocation": {"cpu": 20},
            }
        )
        chain = skill_registry.chain(["negotiation", "strategy_update"])
        results = await chain.run(ctx)
        assert len(results) == 2
        assert all(r.success for r in results)
