"""
Aegis Claude Skills Package.

Exports the SkillRegistry and core classes for use across the system.
"""

from .registry import SkillRegistry
from .base_skill import BaseSkill, SkillContext, SkillResult, SkillExecutionError
from .claude_client import get_claude_client, MockClaudeClient, ClaudeClient
from .pipeline import SkillPipeline, ABRouter, MultiTurnSkill, PipelineResult, ABRouterResult

__all__ = [
    "SkillRegistry",
    "BaseSkill", "SkillContext", "SkillResult", "SkillExecutionError",
    "get_claude_client", "MockClaudeClient", "ClaudeClient",
    "SkillPipeline", "ABRouter", "MultiTurnSkill",
    "PipelineResult", "ABRouterResult",
]
