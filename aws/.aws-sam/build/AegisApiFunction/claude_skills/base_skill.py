"""
Base Skill — Abstract base class for all Claude Skills in Aegis.

Every skill wraps a specific reasoning capability:
  - validated inputs (JSON Schema)
  - Claude-powered reasoning (real or mock)
  - validated structured outputs (JSON Schema)
"""

from __future__ import annotations

import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

import jsonschema

logger = logging.getLogger(__name__)


@dataclass
class SkillContext:
    """
    The input context passed to every skill execution.
    Contains both the specific payload and ambient system state.
    """
    agent_id: str
    agent_type: str
    agent_personality: str          # aggressive | conservative | balanced
    priority_tier: str              # critical | high | normal | low
    payload: dict[str, Any]        # skill-specific inputs
    system_state: dict[str, Any]   # global simulation state snapshot
    memory_context: list[dict]     # relevant past decisions (from memory)
    tick: int = 0                  # current simulation tick


@dataclass
class SkillResult:
    """
    The output returned by every skill execution.
    Always contains a validated, structured payload.
    """
    skill_name: str
    agent_id: str
    tick: int
    success: bool
    output: dict[str, Any]         # validated structured output
    raw_response: str = ""         # raw Claude response (for debugging)
    reasoning_trace: str = ""      # Claude's step-by-step reasoning
    latency_ms: float = 0.0        # time taken to execute
    used_mock: bool = True         # whether mock or real Claude was used
    error: Optional[str] = None


class SkillExecutionError(Exception):
    """Raised when a skill fails after all retries."""
    pass


class BaseSkill(ABC):
    """
    Abstract base class for all Claude Skills.

    Subclasses must define:
        name, version, description,
        input_schema, output_schema,
        system_prompt,
        and implement _build_user_prompt()
    """

    # ── Skill identity ──────────────────────────────────────────────────────
    name: str = "base_skill"
    version: str = "1.0.0"
    description: str = "Base skill — do not use directly"

    # ── Schemas (JSON Schema format) ────────────────────────────────────────
    input_schema: dict = {}
    output_schema: dict = {}

    # ── Claude configuration ─────────────────────────────────────────────────
    system_prompt: str = "You are an enterprise AI decision-making system. Respond only in valid JSON."
    max_tokens: int = 1024
    max_retries: int = 3

    def __init__(self, claude_client):
        self.claude_client = claude_client

    async def execute(self, context: SkillContext) -> SkillResult:
        """
        Main execution entry point.
        1. Validates input against input_schema
        2. Builds Claude prompt
        3. Calls Claude (real or mock)
        4. Parses + validates output
        5. Returns SkillResult
        """
        start = time.monotonic()

        # Validate input
        if self.input_schema:
            try:
                jsonschema.validate(context.payload, self.input_schema)
            except jsonschema.ValidationError as e:
                return SkillResult(
                    skill_name=self.name,
                    agent_id=context.agent_id,
                    tick=context.tick,
                    success=False,
                    output={},
                    error=f"Input validation failed: {e.message}"
                )

        user_prompt = self._build_user_prompt(context)
        full_system = self._build_system_prompt(context)

        raw_response = ""
        for attempt in range(self.max_retries):
            try:
                raw_response = await self.claude_client.complete(
                    system=full_system,
                    user=user_prompt,
                    max_tokens=self.max_tokens,
                    context=context,
                    skill_name=self.name,
                )

                output = self._parse_json(raw_response)

                # Validate output
                if self.output_schema:
                    jsonschema.validate(output, self.output_schema)

                latency = (time.monotonic() - start) * 1000
                return SkillResult(
                    skill_name=self.name,
                    agent_id=context.agent_id,
                    tick=context.tick,
                    success=True,
                    output=output,
                    raw_response=raw_response,
                    reasoning_trace=output.get("reasoning", ""),
                    latency_ms=round(latency, 2),
                    used_mock=self.claude_client.is_mock,
                )

            except (json.JSONDecodeError, jsonschema.ValidationError) as e:
                logger.warning(
                    f"[{self.name}] Attempt {attempt + 1} failed: {e}. Retrying..."
                )

        raise SkillExecutionError(
            f"Skill '{self.name}' failed after {self.max_retries} attempts. "
            f"Last response: {raw_response[:200]}"
        )

    def _build_system_prompt(self, context: SkillContext) -> str:
        return (
            f"{self.system_prompt}\n\n"
            f"You are acting on behalf of agent '{context.agent_id}' "
            f"(type: {context.agent_type}, personality: {context.agent_personality}, "
            f"priority: {context.priority_tier}).\n"
            f"Simulation tick: {context.tick}.\n"
            f"IMPORTANT: Respond ONLY with valid JSON matching the specified output schema. "
            f"No markdown, no explanation outside the JSON."
        )

    @abstractmethod
    def _build_user_prompt(self, context: SkillContext) -> str:
        """Build the user-facing prompt from context. Override in each skill."""
        raise NotImplementedError

    @staticmethod
    def _parse_json(text: str) -> dict:
        """Parse JSON from Claude's response, stripping markdown code blocks if present."""
        text = text.strip()
        if text.startswith("```"):
            # Strip markdown code block
            lines = text.split("\n")
            text = "\n".join(lines[1:-1]) if len(lines) > 2 else text
        return json.loads(text)
