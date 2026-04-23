"""
Claude Skills 2.0 — Skill Composition Pipeline

Enables Unix-pipe-style skill composition:
    pipeline = Pipeline([resource_request_skill, budget_filter_skill, negotiation_skill])
    result = await pipeline.run(context)

And A/B routing — two variants compete, the higher-confidence one wins:
    router = ABRouter(variant_a=NegotiationSkill_v1, variant_b=NegotiationSkill_v2)
    winner = await router.run(context)

Multi-turn conversations — agents hold a rolling dialogue with Claude:
    conversation = MultiTurnSkill(skill, max_turns=3)
    final = await conversation.run(context)
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from .base_skill import BaseSkill, SkillContext, SkillResult

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Skill Composition Pipeline (Unix pipe semantics)
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class PipelineResult:
    """Result of running a full skill pipeline."""
    steps: list[SkillResult]
    final_output: dict[str, Any]
    total_latency_ms: float
    success: bool
    pipeline_name: str
    failed_at_step: Optional[int] = None

    @property
    def reasoning_chain(self) -> list[str]:
        return [s.reasoning_trace for s in self.steps if s.reasoning_trace]


class SkillPipeline:
    """
    Executes skills in sequence. Each skill's output is merged into
    the context payload for the next skill — like piping stdout to stdin.

    Example:
        pipeline = SkillPipeline("allocation_flow", [
            resource_request_skill,
            budget_filter_skill,
            allocation_proposal_skill,
        ])
        result = await pipeline.run(context)
    """

    def __init__(self, name: str, skills: list[BaseSkill], stop_on_failure: bool = True):
        self.name = name
        self.skills = skills
        self.stop_on_failure = stop_on_failure

    async def run(self, context: SkillContext) -> PipelineResult:
        start = time.monotonic()
        steps: list[SkillResult] = []

        logger.info(f"[Pipeline:{self.name}] Starting with {len(self.skills)} skills")

        for i, skill in enumerate(self.skills):
            result = await skill.execute(context)
            steps.append(result)

            if not result.success:
                logger.warning(f"[Pipeline:{self.name}] Step {i} ({skill.name}) failed")
                if self.stop_on_failure:
                    return PipelineResult(
                        steps=steps,
                        final_output={},
                        total_latency_ms=(time.monotonic() - start) * 1000,
                        success=False,
                        pipeline_name=self.name,
                        failed_at_step=i,
                    )
            else:
                # Pipe output into next skill's payload
                context.payload.update(result.output)
                logger.debug(f"[Pipeline:{self.name}] Step {i} ({skill.name}) ✓")

        total_ms = (time.monotonic() - start) * 1000
        logger.info(f"[Pipeline:{self.name}] Completed in {total_ms:.1f}ms")

        return PipelineResult(
            steps=steps,
            final_output=steps[-1].output if steps else {},
            total_latency_ms=round(total_ms, 2),
            success=True,
            pipeline_name=self.name,
        )

    def __or__(self, other: "SkillPipeline | BaseSkill") -> "SkillPipeline":
        """Support pipe operator: pipeline | another_skill"""
        if isinstance(other, BaseSkill):
            return SkillPipeline(self.name, self.skills + [other])
        return SkillPipeline(self.name, self.skills + other.skills)


# ─────────────────────────────────────────────────────────────────────────────
# A/B Skill Router — two variants compete, best confidence wins
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ABRouterResult:
    winner: str          # "a" or "b"
    result: SkillResult
    loser_result: SkillResult
    confidence_delta: float
    reason: str


class ABRouter:
    """
    Runs two skill variants IN PARALLEL and picks the winner by confidence score.
    This enables live LLM routing — discover which reasoning approach works best.

    Example:
        router = ABRouter(
            skill_a=NegotiationSkill_v1(client),
            skill_b=NegotiationSkill_v2(client),
            name="negotiation_ab_test"
        )
        result = await router.run(context)
        print(f"Winner: {result.winner} with confidence {result.result.output['confidence']}")
    """

    def __init__(self, skill_a: BaseSkill, skill_b: BaseSkill, name: str = "ab_test"):
        self.skill_a = skill_a
        self.skill_b = skill_b
        self.name = name
        self._stats = {"a_wins": 0, "b_wins": 0, "total": 0}

    async def run(self, context: SkillContext) -> ABRouterResult:
        # Run both variants concurrently
        result_a, result_b = await asyncio.gather(
            self.skill_a.execute(context),
            self.skill_b.execute(context),
        )

        self._stats["total"] += 1
        conf_a = result_a.output.get("confidence", 0.5) if result_a.success else 0.0
        conf_b = result_b.output.get("confidence", 0.5) if result_b.success else 0.0

        if conf_a >= conf_b:
            self._stats["a_wins"] += 1
            winner, loser = "a", "b"
            winner_result, loser_result = result_a, result_b
        else:
            self._stats["b_wins"] += 1
            winner, loser = "b", "a"
            winner_result, loser_result = result_b, result_a

        delta = abs(conf_a - conf_b)
        reason = (
            f"Variant {winner.upper()} confidence {max(conf_a,conf_b):.2f} vs "
            f"variant {loser.upper()} {min(conf_a,conf_b):.2f} (Δ={delta:.2f})"
        )
        logger.info(f"[ABRouter:{self.name}] {reason}")

        return ABRouterResult(
            winner=winner,
            result=winner_result,
            loser_result=loser_result,
            confidence_delta=delta,
            reason=reason,
        )

    @property
    def win_rates(self) -> dict:
        total = max(self._stats["total"], 1)
        return {
            "a_win_rate": round(self._stats["a_wins"] / total, 2),
            "b_win_rate": round(self._stats["b_wins"] / total, 2),
            "total_runs": self._stats["total"],
        }


# ─────────────────────────────────────────────────────────────────────────────
# Multi-turn Skill Conversation
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ConversationTurn:
    turn: int
    prompt: str
    response: dict[str, Any]
    confidence: float
    reasoning: str


@dataclass
class MultiTurnResult:
    turns: list[ConversationTurn]
    final_output: dict[str, Any]
    total_turns_used: int
    converged: bool
    final_confidence: float


class MultiTurnSkill:
    """
    Wraps a skill in a multi-turn conversation loop.
    The agent refines its response across multiple Claude turns,
    building context and converging to a higher-confidence decision.

    Turn 1: Initial reasoning
    Turn 2: Critique and refine
    Turn 3: Final commitment

    Stops early if confidence exceeds `convergence_threshold`.
    """

    def __init__(
        self,
        skill: BaseSkill,
        max_turns: int = 3,
        convergence_threshold: float = 0.92,
    ):
        self.skill = skill
        self.max_turns = max_turns
        self.convergence_threshold = convergence_threshold

    async def run(self, context: SkillContext) -> MultiTurnResult:
        turns: list[ConversationTurn] = []
        conversation_history: list[dict] = []

        for turn_num in range(self.max_turns):
            # Inject conversation history into payload
            context.payload["conversation_history"] = conversation_history
            context.payload["turn_number"] = turn_num
            context.payload["is_final_turn"] = (turn_num == self.max_turns - 1)

            result = await self.skill.execute(context)
            confidence = result.output.get("confidence", 0.5)
            reasoning = result.output.get("reasoning", "")

            turn = ConversationTurn(
                turn=turn_num,
                prompt=context.payload.get("_last_prompt", ""),
                response=result.output,
                confidence=confidence,
                reasoning=reasoning,
            )
            turns.append(turn)

            # Add to conversation history for next turn
            conversation_history.append({
                "turn": turn_num,
                "output_summary": {k: v for k, v in result.output.items()
                                   if k not in ("reasoning",)},
                "confidence": confidence,
            })

            # Inject critique prompt for next turn
            if confidence >= self.convergence_threshold:
                logger.info(f"[MultiTurn:{self.skill.name}] Converged at turn {turn_num} "
                           f"(confidence={confidence:.2f})")
                break

            context.payload["critique_previous"] = (
                f"Your turn {turn_num} response had confidence {confidence:.2f}. "
                f"Re-evaluate and improve. Focus on: "
                f"{'higher bid justification' if confidence < 0.7 else 'refining trade-offs'}."
            )

        final = turns[-1].response
        return MultiTurnResult(
            turns=turns,
            final_output=final,
            total_turns_used=len(turns),
            converged=turns[-1].confidence >= self.convergence_threshold,
            final_confidence=turns[-1].confidence,
        )
