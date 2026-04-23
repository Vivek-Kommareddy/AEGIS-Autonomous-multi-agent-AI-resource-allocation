"""
Skill: compliance_check — SOC2, PCI-DSS, GDPR regulatory compliance verification.

Every resource allocation is checked against regulatory requirements:
  - SOC2: Availability, Confidentiality, Processing Integrity controls
  - PCI-DSS: Payment card data environment isolation requirements
  - GDPR: Data residency, processing purpose limitation
  - Internal SLA contracts: Binding service level agreements
  - Audit trail: Every allocation decision is compliance-logged

This is non-negotiable for Fortune 500 financial institutions.
"""

from ..base_skill import BaseSkill, SkillContext


class ComplianceCheckSkill(BaseSkill):
    name = "compliance_check"
    version = "2.0.0"
    description = (
        "Validates every resource allocation against SOC2, PCI-DSS, and GDPR frameworks. "
        "Generates compliance attestations for each tick. "
        "Flags violations before they reach production. Non-negotiable for regulated industries."
    )

    output_schema = {
        "type": "object",
        "required": ["compliant", "frameworks_checked", "confidence"],
        "properties": {
            "reasoning":           {"type": "string"},
            "compliant":           {"type": "boolean"},
            "frameworks_checked":  {"type": "array", "items": {"type": "string"}},
            "violations":          {"type": "array"},
            "warnings":            {"type": "array", "items": {"type": "string"}},
            "attestation_id":      {"type": "string"},
            "risk_level":          {"type": "string"},
            "remediation_steps":   {"type": "array", "items": {"type": "string"}},
            "block_allocation":    {"type": "boolean"},
            "audit_log_entry":     {"type": "object"},
            "confidence":          {"type": "number"},
        },
    }

    system_prompt = (
        "You are an enterprise regulatory compliance AI for a Fortune 500 financial institution. "
        "Check all resource allocations against SOC2 Type II, PCI-DSS Level 1, and GDPR Article 32. "
        "Issue compliance attestations. Block non-compliant allocations. "
        "Generate audit log entries for every decision. Respond only with valid JSON."
    )

    def _build_user_prompt(self, ctx: SkillContext) -> str:
        allocations = ctx.payload.get("allocations", {})
        agent_types = ctx.payload.get("agent_types", {})
        tick = ctx.tick
        return (
            f"Compliance check for tick {tick} allocations.\n"
            f"Allocations: {allocations}\n"
            f"Agent types: {agent_types}\n\n"
            f"Check against:\n"
            f"  SOC2: fraud_detection must maintain ≥85% allocation (availability control)\n"
            f"  PCI-DSS: payments_api compute must be isolated, no resource sharing with analytics\n"
            f"  GDPR: ml_training cannot use production customer data segments at >90% memory\n"
            f"  Internal SLA: all critical services ≥80% allocation or escalate\n\n"
            f"Issue attestation ID. Flag any violations. Block if critical. "
            f"Respond only with valid JSON."
        )
