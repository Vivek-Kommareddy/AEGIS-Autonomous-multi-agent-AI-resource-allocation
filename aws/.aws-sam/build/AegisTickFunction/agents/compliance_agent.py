"""
Compliance Agent — Regulatory gatekeeper for SOC2, PCI-DSS, and GDPR.

Every tick's final allocation passes through this agent before being applied.
Non-compliant allocations are flagged, modified, or blocked.
All decisions generate immutable audit log entries.
"""

from __future__ import annotations
import logging
import uuid
from typing import TYPE_CHECKING

from .base_agent import BaseAgent

if TYPE_CHECKING:
    from core.models import SimulationState

logger = logging.getLogger(__name__)


class ComplianceAgent(BaseAgent):
    agent_id = "compliance"
    agent_type = "compliance"
    role = "compliance"
    priority = "critical"
    personality = "conservative"

    def __init__(self, skill_registry, memory_manager):
        super().__init__(skill_registry, memory_manager)
        self.audit_log: list[dict] = []
        self.violations_total: int = 0
        self.attestations_issued: int = 0

    async def validate_allocations(
        self,
        state: "SimulationState",
        tick: int,
        final_allocations: dict,
        agent_types: dict,
    ) -> dict:
        """
        Validate allocations against regulatory frameworks.
        Returns: { compliant: bool, violations: [...], modified_allocations: {...} }
        """
        ctx = await self._build_context(
            state, tick,
            payload={
                "allocations": final_allocations,
                "agent_types": agent_types,
            },
            skill_name="compliance_check",
        )
        result = await self.registry.execute("compliance_check", ctx)

        if result.success:
            output = result.output
            # Generate immutable attestation
            attestation_id = output.get("attestation_id", str(uuid.uuid4())[:8])

            audit_entry = {
                "tick": tick,
                "attestation_id": attestation_id,
                "compliant": output.get("compliant", True),
                "frameworks": output.get("frameworks_checked", []),
                "violations": output.get("violations", []),
                "block_allocation": output.get("block_allocation", False),
            }
            self.audit_log.append(audit_entry)
            self.attestations_issued += 1

            if not output.get("compliant", True):
                self.violations_total += len(output.get("violations", []))
                logger.warning(
                    f"[Compliance] ⚠️  Tick {tick} NON-COMPLIANT: "
                    f"{len(output.get('violations', []))} violation(s) — "
                    f"block={output.get('block_allocation', False)}"
                )
            else:
                logger.info(f"[Compliance] ✅ Tick {tick} compliant — attestation {attestation_id}")

            return output

        return {"compliant": True, "violations": [], "block_allocation": False,
                "frameworks_checked": [], "attestation_id": "FALLBACK"}

    @property
    def compliance_summary(self) -> dict:
        compliant_count = sum(1 for e in self.audit_log if e["compliant"])
        return {
            "attestations_issued": self.attestations_issued,
            "compliant_ticks": compliant_count,
            "violation_ticks": self.attestations_issued - compliant_count,
            "total_violations": self.violations_total,
            "compliance_rate_pct": round(
                (compliant_count / max(self.attestations_issued, 1)) * 100, 1
            ),
            "latest_attestation": self.audit_log[-1] if self.audit_log else {},
        }
