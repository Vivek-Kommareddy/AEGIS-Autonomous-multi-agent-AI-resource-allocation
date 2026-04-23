"""
Skill Registry — Central hub for discovering, registering, and executing Claude Skills.

Usage:
    registry = SkillRegistry(claude_client)
    result = await registry.execute("negotiation", context)
    all_skills = registry.list_all()
"""

from __future__ import annotations

import logging
from typing import Optional

from .base_skill import BaseSkill, SkillContext, SkillResult
from .skills.resource_request_skill import ResourceRequestSkill
from .skills.budget_analysis_skill import BudgetAnalysisSkill
from .skills.sla_assessment_skill import SLAAssessmentSkill
from .skills.allocation_proposal_skill import AllocationProposalSkill
from .skills.negotiation_skill import NegotiationSkill
from .skills.mediation_skill import MediationSkill
from .skills.strategy_update_skill import StrategyUpdateSkill
from .skills.load_forecast_skill import LoadForecastSkill
from .skills.coalition_skill import CoalitionFormationSkill
from .skills.anomaly_detection_skill import AnomalyDetectionSkill
from .skills.compliance_skill import ComplianceCheckSkill
from .skills.carbon_optimization_skill import CarbonOptimizationSkill

logger = logging.getLogger(__name__)


class SkillChain:
    """Executes a sequence of skills, passing outputs as inputs to the next."""

    def __init__(self, skills: list[BaseSkill]):
        self.skills = skills

    async def run(self, context: SkillContext) -> list[SkillResult]:
        results = []
        for skill in self.skills:
            result = await skill.execute(context)
            results.append(result)
            # Merge output into payload for the next skill
            context.payload.update(result.output)
        return results


class SkillRegistry:
    """
    Registry for all Claude Skills in Aegis.
    Skills are registered at startup and retrieved by name.
    """

    def __init__(self, claude_client):
        self._skills: dict[str, BaseSkill] = {}
        self._client = claude_client
        self._register_default_skills()

    def _register_default_skills(self):
        default_skills = [
            ResourceRequestSkill(self._client),
            BudgetAnalysisSkill(self._client),
            SLAAssessmentSkill(self._client),
            AllocationProposalSkill(self._client),
            NegotiationSkill(self._client),
            MediationSkill(self._client),
            StrategyUpdateSkill(self._client),
            # ── Next-gen skills ────────────────────────────────────────────
            LoadForecastSkill(self._client),
            CoalitionFormationSkill(self._client),
            AnomalyDetectionSkill(self._client),
            ComplianceCheckSkill(self._client),
            CarbonOptimizationSkill(self._client),
        ]
        for skill in default_skills:
            self.register(skill)

    def register(self, skill: BaseSkill) -> None:
        if skill.name in self._skills:
            logger.warning(f"Overwriting existing skill: {skill.name}")
        self._skills[skill.name] = skill
        logger.debug(f"Registered skill: {skill.name} v{skill.version}")

    def get(self, name: str) -> BaseSkill:
        if name not in self._skills:
            raise KeyError(f"Skill '{name}' not found. Available: {list(self._skills.keys())}")
        return self._skills[name]

    async def execute(self, name: str, context: SkillContext) -> SkillResult:
        skill = self.get(name)
        logger.debug(f"Executing skill '{name}' for agent '{context.agent_id}' at tick {context.tick}")
        result = await skill.execute(context)
        if result.success:
            logger.debug(f"Skill '{name}' succeeded in {result.latency_ms:.1f}ms")
        else:
            logger.error(f"Skill '{name}' failed: {result.error}")
        return result

    def chain(self, skill_names: list[str]) -> SkillChain:
        skills = [self.get(name) for name in skill_names]
        return SkillChain(skills)

    def list_all(self) -> list[dict]:
        return [
            {
                "name": s.name,
                "version": s.version,
                "description": s.description,
            }
            for s in self._skills.values()
        ]
