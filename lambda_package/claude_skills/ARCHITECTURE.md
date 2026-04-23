# Aegis — Claude Skills Architecture

## What Are Claude Skills?

A **Claude Skill** is a self-contained AI reasoning module that wraps a specific cognitive capability
behind a clean, schema-validated interface. Rather than treating Claude as a chatbot, skills treat
Claude as a structured decision engine — inputs are validated, outputs are guaranteed to match a schema,
and each skill can be registered, discovered, composed, and chained.

```
┌─────────────────────────────────────────────────────────────────┐
│                    CLAUDE SKILLS ARCHITECTURE                   │
│                                                                 │
│  ┌───────────┐     ┌──────────────┐     ┌────────────────────┐ │
│  │   Agent   │────▶│ Skill Registry│────▶│   Skill Executor   │ │
│  │  (caller) │     │  (discovery) │     │  (invoke + parse)  │ │
│  └───────────┘     └──────────────┘     └────────────────────┘ │
│                                                  │              │
│                           ┌──────────────────────┤             │
│                           ▼                      ▼             │
│                  ┌─────────────────┐  ┌─────────────────────┐  │
│                  │  MockClaude     │  │   Real Claude API   │  │
│                  │  (local dev)    │  │ (anthropic SDK)     │  │
│                  └─────────────────┘  └─────────────────────┘  │
│                           │                      │              │
│                           └──────────┬───────────┘             │
│                                      ▼                          │
│                          ┌────────────────────┐                 │
│                          │  Structured Output │                 │
│                          │  (JSON + Schema)   │                 │
│                          └────────────────────┘                 │
└─────────────────────────────────────────────────────────────────┘
```

## Skill Anatomy

Every skill follows this contract:

```python
class MySkill(BaseSkill):
    name        = "skill_name"           # unique identifier
    version     = "1.0.0"               # semver
    description = "What this skill does" # used for discovery
    
    input_schema  = { ... }  # JSON Schema — validated before execution
    output_schema = { ... }  # JSON Schema — Claude's response is validated against this
    
    system_prompt = "..."    # skill-specific Claude system prompt
    
    async def execute(self, context: SkillContext) -> SkillResult:
        ...
```

## The 7 Core Skills

| Skill | Agent | Purpose |
|-------|-------|---------|
| `resource_request` | Service Agents | Formulate a resource request with justification |
| `budget_analysis` | Cost Controller | Analyze total requests vs budget constraints |
| `sla_assessment` | Reliability Agent | Flag services at SLA risk |
| `allocation_proposal` | Allocator | Propose a fair initial allocation |
| `negotiation` | Service Agents | Counter-propose when under-allocated |
| `mediation_decision` | Mediator | Render a final binding allocation decision |
| `strategy_update` | All Agents | Learn from outcomes and adapt future strategy |

## Skill Chaining

Skills can be chained — one skill's output feeds the next:

```
ResourceRequest ──▶ AllocationProposal ──▶ Negotiation ──▶ MediationDecision
       │                    │                    │                  │
    (agent)           (allocator)          (agent, if           (mediator,
   context            sees all             underfunded)          final)
                       requests
```

## Structured Output Enforcement

Claude is instructed to respond ONLY in JSON. The skill executor:
1. Parses the JSON
2. Validates against `output_schema` using jsonschema
3. Retries up to `max_retries` times if malformed
4. Raises `SkillExecutionError` if all retries fail

This makes Claude **deterministic** and **composable** — not just conversational.

## Mock vs Real Mode

Set `USE_REAL_CLAUDE=true` in `.env` to use the real Anthropic API.
By default, the `MockClaudeClient` returns contextually appropriate responses
based on agent personality, system state, and negotiation history.

## Skill Registry API

```python
registry = SkillRegistry()

# Get a skill by name
skill = registry.get("negotiation")

# List all skills
skills = registry.list_all()

# Execute a skill
result = await registry.execute("resource_request", context)

# Chain skills
chain = registry.chain(["resource_request", "negotiation"])
result = await chain.run(context)
```

## Why This Matters for Enterprise AI

Traditional LLM usage: `prompt → free text response`  
Claude Skills pattern: `validated input → structured reasoning → validated output`

This is the difference between a chatbot and a **reliable AI decision component** that
can be audited, tested, versioned, and deployed in production enterprise systems.
