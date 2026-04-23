# Aegis — Autonomous Enterprise Resource Economy

> A distributed multi-agent AI system where **13 autonomous agents** negotiate, form coalitions, and adapt their strategies in real time to solve one of the most expensive operational problems in modern enterprise: **multi-cloud resource allocation under budget, SLA, and carbon constraints**. Built on a first-class **Claude Skills architecture** — every agent decision is a schema-validated, versioned, auditable call into a structured LLM reasoning layer.

<p align="center">
  <img alt="Status"  src="https://img.shields.io/badge/status-active-22c55e">
  <img alt="Live"    src="https://img.shields.io/badge/live-AWS-FF9900?logo=amazonaws&logoColor=white">
  <img alt="Python"  src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi&logoColor=white">
  <img alt="React"   src="https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=white">
  <img alt="Claude"  src="https://img.shields.io/badge/Claude-Skills-8b6ef7">
  <img alt="Tests"   src="https://img.shields.io/badge/tests-40%2B%20passing-green">
</p>

> **Live on AWS (v1.1)** — Dashboard: http://aegis-dev-089029532020.s3-website-us-east-1.amazonaws.com · API: `https://25q9m595m8.execute-api.us-east-1.amazonaws.com/dev` · Region: `us-east-1` · Stack: `aegis-stack`. Serverless: S3 static site + Lambda-wrapped FastAPI (via Mangum) behind API Gateway + a second Lambda fired by an EventBridge 1-minute schedule that advances a simulation tick and persists to DynamoDB (`archon-memory-dev`). Inside AWS Free Tier.

---

## Table of Contents

1. [What Aegis Is (and Why It Matters)](#1-what-aegis-is-and-why-it-matters)
2. [Live Demo at a Glance](#2-live-demo-at-a-glance)
3. [System Architecture](#3-system-architecture)
4. [The 13 Autonomous Agents](#4-the-13-autonomous-agents)
5. [The Claude Skills Layer — Deep Dive](#5-the-claude-skills-layer--deep-dive)
6. [Game Theory, Learning, and Multi-Cloud Arbitrage](#6-game-theory-learning-and-multi-cloud-arbitrage)
7. [The Negotiation Tick Loop](#7-the-negotiation-tick-loop)
8. [Memory, Observability, and Audit](#8-memory-observability-and-audit)
9. [Quick Start](#9-quick-start)
10. [Running the Real Claude API](#10-running-the-real-claude-api)
11. [Testing](#11-testing)
12. [Project Layout](#12-project-layout)
13. [AWS Deployment](#13-aws-deployment)
14. [Extending Aegis](#14-extending-aegis)
15. [Roadmap](#15-roadmap)
16. [Contributing](#16-contributing)
17. [License](#17-license)

---

## 1. What Aegis Is (and Why It Matters)

Large organizations routinely waste **20–40% of their cloud spend** because static rules — Terraform quotas, Kubernetes limits, hand-tuned autoscalers — can't react to the real-time tension between cost, performance, and regulatory constraints. Aegis rejects the static-rule approach entirely.

Instead, Aegis treats the enterprise as a **live resource economy** where every internal service is an autonomous agent with its own priorities, SLAs, and adaptive strategy. Thirteen agents negotiate a binding allocation **every tick** — bidding for CPU/GPU/memory/network, forming coalitions, invoking red-team attacks, and optimizing for carbon — while a structured LLM reasoning layer renders every decision as schema-validated JSON, not chat transcripts.

**Real problems Aegis models:**

- Services competing for scarce GPUs during ML training windows
- Budget crunches that force critical services to push back low-priority batch jobs
- SLA-driven override scenarios where reliability must win over cost
- Multi-region / multi-cloud placement under latency + carbon-intensity constraints
- Adversarial stress testing where a Red-Team agent simulates compromised services
- Game-theoretic coalitions where small services pool bids for Shapley-fair outcomes

This is not an LLM chatbot. Aegis is an **autonomous, deterministic, auditable decision system** that happens to use an LLM as its reasoning primitive.

---

## 2. Live Demo at a Glance

After `./run.sh`, open `http://localhost:8000` and you will see:

- A real-time **force-directed network graph** (D3) of all 13 agents arranged in three concentric rings — Control, Services, Intelligence — with live message pulses routed along edges
- A **negotiation workspace** on the right: select a scenario, fire a mid-run injection, and inspect the complete 12-phase negotiation thread for any cycle
- **Resource utilization** and **cost-vs-efficiency** charts updating live from WebSocket broadcasts
- A **Playbook & FAQ** page for new users, an **Audit** page for post-mortem review of any historical cycle, and **inspectable agent cards** for every agent with their personality, SLA, and recent reasoning trace

Nothing disappears when the engine stops — every request, counter-offer, binding decision, and reasoning trace is persisted.

---

## 3. System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                               AEGIS                                         │
│                                                                             │
│  Browser (React 18 + D3 + Chart.js — single-file, zero build)               │
│      │                                                                      │
│      │  WebSocket  ── real-time state + event firehose                      │
│      ▼                                                                      │
│  FastAPI 0.111  ───▶  SimulationEngine  (async tick loop, 2s default)       │
│                              │                                              │
│          ┌───────────────────┼───────────────────┬────────────────────┐     │
│          ▼                   ▼                   ▼                    ▼     │
│    EconomyEngine      CommunicationLayer    MemoryManager      MultiCloud   │
│    (pricing /         (pub/sub bus          (SQLite +          Engine       │
│     SLA penalties /   + streaming           TF-IDF vector      (AWS/Azure/  │
│     budget settle)    partitions)           memory)            GCP arbitrage)│
│          │                                                                  │
│          │    ┌────────────────────────────────────────────────────┐        │
│          └───▶│               CLAUDE SKILLS LAYER                  │        │
│               │                                                    │        │
│               │    SkillRegistry (discovery + chaining)            │        │
│               │          │                                         │        │
│               │          ├─▶ 7 core skills    (negotiation loop)   │        │
│               │          └─▶ 5 next-gen skills (forecast, Shapley, │        │
│               │                                 anomaly, policy,   │        │
│               │                                 carbon)            │        │
│               │                                                    │        │
│               │    ClaudeClient  ←── USE_REAL_CLAUDE=true ──▶  Anthropic    │
│               │          │                                   (claude-opus   │
│               │          └── default ──▶ MockClaudeClient     / sonnet)     │
│               │                          (zero-cost dev)                    │
│               └────────────────────────────────────────────────────┘        │
│                                   │                                         │
│          ┌────────────────────────▼────────────────────────┐                │
│          │                    13 AGENTS                    │                │
│          │                                                 │                │
│          │  SERVICES (4)   CONTROL (4)    INTELLIGENCE (5) │                │
│          │  Fraud          Allocator      Predictor        │                │
│          │  Payments       Cost Ctrl      Red Team         │                │
│          │  Analytics      Reliability    Sustainability   │                │
│          │  ML Training    Mediator       Compliance       │                │
│          │                                Coalition Broker │                │
│          └─────────────────────────────────────────────────┘                │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Layer responsibilities:**

- **SimulationEngine** drives a deterministic tick loop; each tick is one complete negotiation.
- **EconomyEngine** prices resources, settles bids, applies SLA penalties, and deducts from the tick budget.
- **CommunicationLayer** is a pub/sub bus with partitioned streaming semantics (`streaming_layer.py`), enabling horizontal partitioning of agent traffic.
- **MemoryManager** persists every decision to SQLite and keeps a TF-IDF vector index for semantic recall inside prompts.
- **MultiCloudEngine** scores AWS/Azure/GCP region placements on a weighted blend of spot cost (55%), carbon intensity (35%), and latency SLA (10%).
- **Claude Skills Layer** is where every agent decision actually gets made.
- **Agents** are thin orchestrators — they route context into skills and broadcast outcomes.

---

## 4. The 13 Autonomous Agents

Aegis runs three rings of agents, each with a distinct role in the economy.

### Service Agents (4) — they demand resources

| Agent | Priority | Personality | Role |
|-------|----------|-------------|------|
| **FraudDetection** | Critical | Balanced | Real-time fraud scoring; cannot be deferred |
| **PaymentsAPI** | High | Aggressive | Customer-facing API traffic; latency-sensitive |
| **Analytics** | Normal | Conservative | Batch analytics; can be deferred under budget pressure |
| **MLTraining** | Low | Conservative | Model training; opportunistically runs when slack exists |

### Control Agents (4) — they govern the economy

| Agent | Role |
|-------|------|
| **ResourceAllocator** | Computes a priority-weighted initial allocation proposal |
| **CostController** | Watches the budget, flags `WITHIN / TIGHT / OVER`, vetoes if needed |
| **ReliabilityAgent** | Assesses SLA risk per service and escalates breaches |
| **Mediator** | Renders the final **binding** allocation after negotiation |

### Intelligence Agents (5) — they add strategic depth

| Agent | Role |
|-------|------|
| **Predictor** | Forecasts future load on every resource type using the `load_forecast` skill; allocator uses this for pre-emptive allocation |
| **RedTeam** | Fires adversarial patterns (price spikes, regional failures, request floods, budget cuts) to stress-test the system |
| **Sustainability** | Calls the `carbon_optimization` skill to propose carbon-aware placement via the MultiCloudEngine |
| **Compliance** | Applies `compliance_check` skill across all decisions to enforce regional data residency, audit policy, and approval rules |
| **CoalitionBroker** | Runs **Shapley-value coalition analysis** so small services can pool bids and share surplus fairly |

Every agent exposes: `id`, `priority`, `personality`, live `satisfaction_pct`, `bid_multiplier` (learned), `recent_decisions`, and a reasoning trace.

---

## 5. The Claude Skills Layer — Deep Dive

> **This is the core intellectual contribution.**

### 5.1 What a "Claude Skill" Is

A Claude Skill is a **typed, versioned, schema-validated reasoning primitive**. It treats Claude not as a chatbot but as a **deterministic decision component** that can be composed, retried, audited, and replaced.

```
Traditional LLM usage:    prompt → free text → parse manually → hope
Claude Skills pattern:    validated input → reasoning → validated JSON → guaranteed
```

Every skill in `claude_skills/skills/` extends `BaseSkill` and declares:

```python
class NegotiationSkill(BaseSkill):
    name          = "negotiation"
    version       = "1.0.0"
    description   = "Service agent counter-proposal logic"

    input_schema  = { ... }   # JSON Schema — validated before Claude is called
    output_schema = { ... }   # JSON Schema — Claude's JSON response must match

    system_prompt = """You are a service-agent negotiator..."""

    async def execute(self, context: SkillContext) -> SkillResult:
        prompt   = self._build_user_prompt(context)
        response = await self._client.complete(system=self.system_prompt,
                                               user=prompt,
                                               output_schema=self.output_schema)
        return SkillResult(success=True,
                           output=response,
                           latency_ms=elapsed)
```

### 5.2 The Full 12-Skill Catalog

**Core negotiation skills (v1.0.0)** — the main tick loop

| # | Skill | Caller | Decision it produces |
|---|-------|--------|---------------------|
| 1 | `resource_request` | Service agents | CPU/GPU/memory ask + justification |
| 2 | `budget_analysis` | CostController | `WITHIN` / `TIGHT` / `OVER` verdict |
| 3 | `sla_assessment` | ReliabilityAgent | List of services at SLA risk, severity |
| 4 | `allocation_proposal` | ResourceAllocator | Priority-weighted initial split |
| 5 | `negotiation` | Service agents | `ACCEPT` / `COUNTER` / `ESCALATE` |
| 6 | `mediation_decision` | Mediator | Final binding allocation + justification |
| 7 | `strategy_update` | All agents | New `bid_multiplier` + lessons learned |

**Next-gen skills (v2.0.0)** — the intelligence ring

| # | Skill | Caller | Decision it produces |
|---|-------|--------|---------------------|
| 8 | `load_forecast` | Predictor | Per-resource N-tick demand forecast |
| 9 | `coalition_formation` | CoalitionBroker | Proposed coalitions + Shapley payouts |
| 10 | `anomaly_detection` | RedTeam | Anomaly score + attack classification |
| 11 | `compliance_check` | Compliance | Policy violations + remediation plan |
| 12 | `carbon_optimization` | Sustainability | Region-level placement advice + kgCO₂/hr delta |

### 5.3 Structured-Output Enforcement

Claude is instructed to respond **only** in JSON. The skill executor:

1. Parses the response
2. Validates it against `output_schema` using [`jsonschema`](https://python-jsonschema.readthedocs.io/)
3. On schema failure, **retries up to `max_retries` times** with escalating diagnostics in the prompt
4. Raises `SkillExecutionError` if all retries fail (fail-closed)

Result: agents never get a malformed payload. Claude becomes a **reliable component**.

### 5.4 Skill Chaining

```python
chain = registry.chain([
    "resource_request",
    "allocation_proposal",
    "negotiation",
    "mediation_decision",
])
results = await chain.run(context)   # each skill's output feeds the next
```

### 5.5 Mock vs Real Claude

- **Default (mock)** — `MockClaudeClient` returns contextually appropriate JSON based on agent personality, tick history, and system state. Zero cost, zero latency, ideal for CI and offline development.
- **Production** — set `USE_REAL_CLAUDE=true` in `.env` and the exact same skills route to the Anthropic SDK (`claude-opus-4-6` / `claude-sonnet-4-6`).

Because the skills are schema-bounded, switching between the two is a **one-line environment flip** with zero code changes.

### 5.6 Why This Matters

Treating the LLM as a **versioned, schema-validated skill primitive** (instead of raw prompting) gives Aegis:

- **Auditability** — every decision traces to a skill name, version, input, and validated output.
- **Composability** — skills chain; output of one becomes payload of the next.
- **Replaceability** — any skill can be swapped (new LLM, fine-tuned model, rule engine) without touching agents.
- **Testability** — each skill has unit tests against golden inputs (`tests/test_skills.py`).
- **Safety** — schema validation is the first line of defence against LLM hallucination.

This is the difference between *using* an LLM and *engineering with* one.

---

## 6. Game Theory, Learning, and Multi-Cloud Arbitrage

Aegis is not just plumbing on top of an LLM — the economy itself is built on real mechanisms.

### 6.1 Priority-Weighted Allocation

The allocator solves a constrained proportional allocation:

```
allocation_i = capacity · (priority_weight_i · bid_i) / Σ_j (priority_weight_j · bid_j)
```

where `priority_weight ∈ {critical: 4, high: 3, normal: 2, low: 1}`. This is tie-broken by the reliability agent's SLA-risk score, so a Normal-priority service with an imminent SLA breach can outbid a High-priority service that is comfortably inside its SLO.

### 6.2 Shapley-Value Coalition Formation

When the CoalitionBroker detects fragmented demand, it proposes coalitions and computes each member's **Shapley value**:

```
φ_i(v) = Σ_{S ⊆ N \ {i}}  (|S|! · (n − |S| − 1)! / n!) · (v(S ∪ {i}) − v(S))
```

This is the unique fair division of the coalition surplus; agents accept a coalition only if their Shapley payout exceeds their solo expected utility. Implementation lives in `claude_skills/skills/coalition_skill.py` and `agents/coalition_broker.py`.

### 6.3 Adaptive Bid-Multiplier Learning

Every agent maintains a private `bid_multiplier ∈ [0.5, 2.0]`. After each tick, the `strategy_update` skill updates it based on:

- whether the agent was under-allocated or over-allocated
- whether its SLA was breached
- what its personality dictates (`aggressive` agents raise faster; `conservative` agents retreat faster)

Over many ticks, the population converges to a **Nash-like equilibrium** where no agent unilaterally benefits from changing its bid strategy. You can watch this live: the cost-vs-efficiency chart trends toward the Pareto frontier within ~15–25 ticks in most scenarios.

### 6.4 Multi-Cloud Arbitrage

`core/multicloud_engine.py` scores every (cloud × region) pair on a composite:

```
score = 0.55 · (1 − normalized_spot_cost)
      + 0.35 · (1 − normalized_carbon_intensity)
      + 0.10 · (1 − normalized_latency_ms)
```

The Sustainability agent then invokes the `carbon_optimization` skill to propose migrations that reduce kgCO₂/hr while staying inside latency SLOs.

### 6.5 Adversarial Red-Teaming

The RedTeam agent periodically fires one of:

- `price_spike` — 3× spot surge in a single region
- `regional_failure` — a region goes dark
- `request_flood` — a service's demand spikes 10×
- `budget_cut` — tick budget drops 50%

The rest of the system must adapt in real time. The `anomaly_detection` skill closes the loop by scoring how quickly Aegis *notices* the attack.

---

## 7. The Negotiation Tick Loop

Each tick (default 2 s, configurable) executes this deterministic pipeline:

```
Tick N:
  1. predictor       → load_forecast       → demand forecast
  2. service agents  → resource_request    → bids + justification
  3. cost_controller → budget_analysis     → verdict
  4. reliability     → sla_assessment      → at-risk list
  5. allocator       → allocation_proposal → priority-weighted proposal
  6. coalition_broker→ coalition_formation → Shapley-fair coalitions (if any)
  7. service agents  → negotiation         → ACCEPT / COUNTER / ESCALATE
  8. mediator        → mediation_decision  → FINAL BINDING allocation
  9. compliance      → compliance_check    → policy veto / remediation
 10. sustainability  → carbon_optimization → optional cross-region migrate
 11. economy_engine  → settle costs, apply SLA penalties, deduct budget
 12. all agents      → strategy_update     → update bid_multiplier for tick N+1
 13. red_team        → anomaly_detection   → adversarial probe (stochastic)
 14. websocket       → broadcast state + firehose events to all browsers
 15. memory_manager  → persist full tick to SQLite + vector index
```

Every phase is surfaced to the UI in real time through WebSocket events, and every phase is replayable from the Audit page.

---

## 8. Memory, Observability, and Audit

### Memory

- **SQLite (`memory/memory_manager.py`)** — every agent event, every binding decision, every SLA breach.
- **TF-IDF vector memory (`memory/vector_memory.py`)** — semantic recall. Agents retrieve the 5 most relevant past decisions before negotiating, which flows into Claude's prompt as `memory_context`.

### Observability

- **WebSocket firehose** — every phase transition, every message, every decision is streamed to any connected browser.
- **Structured logs** — every skill invocation logs `name`, `version`, `latency_ms`, `input`, `output`, and agent context.
- **Live dashboard** — force-directed D3 network with pulse routing, Chart.js resource / cost-efficiency charts, agent inspection modal with full recent-decisions trace.

### Audit

The Audit page walks any historical cycle phase-by-phase: agent, skill invoked, JSON input, JSON output, latency, resulting decision. Nothing disappears when the engine stops.

---

## 9. Quick Start

### Prerequisites

- Python 3.10+
- (Optional) Anthropic API key if you want the real LLM

### One-command startup

```bash
git clone <your-fork>
cd aegis
chmod +x run.sh
./run.sh
```

The script creates a venv, installs `requirements.txt`, copies `.env.example → .env`, and starts Uvicorn on port `8000`.

Open **`http://localhost:8000`** and click **▶ Start**.

### Manual setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

Swagger UI: `http://localhost:8000/docs`.

---

## 10. Running the Real Claude API

```bash
# in .env
USE_REAL_CLAUDE=true
ANTHROPIC_API_KEY=sk-ant-...
CLAUDE_MODEL=claude-opus-4-6      # or claude-sonnet-4-6 for cheaper runs
```

Restart the server. All 12 skills will now route through the Anthropic SDK. Latency goes from ~0 ms (mock) to ~1–3 s per skill invocation; a full 15-phase tick typically takes 8–15 s on Opus, 3–6 s on Sonnet. Output schema validation + retry behave identically in both modes.

---

## 11. Testing

```bash
source venv/bin/activate
pytest tests/ -v
```

- `test_skills.py` — skill registry, schema validation, retry logic, chaining
- `test_agents.py` — agent behavior, personality effects, bid-multiplier learning
- `test_economy.py` — pricing, SLA penalties, budget settlement
- `test_simulation.py` — end-to-end tick-loop integration
- `test_memory.py` — SQLite persistence + vector recall

Coverage:

```bash
pip install pytest-cov
pytest tests/ --cov=. --cov-report=term-missing
```

---

## 12. Project Layout

```
aegis/
├── claude_skills/              Structured LLM reasoning layer
│   ├── ARCHITECTURE.md         Full design doc for the skills pattern
│   ├── base_skill.py           BaseSkill + SkillContext + SkillResult
│   ├── registry.py             SkillRegistry + SkillChain
│   ├── claude_client.py        Real Anthropic SDK + MockClaudeClient
│   ├── pipeline.py             Multi-skill orchestration helpers
│   └── skills/                 12 skill implementations
│       ├── resource_request_skill.py
│       ├── budget_analysis_skill.py
│       ├── sla_assessment_skill.py
│       ├── allocation_proposal_skill.py
│       ├── negotiation_skill.py
│       ├── mediation_skill.py
│       ├── strategy_update_skill.py
│       ├── load_forecast_skill.py
│       ├── coalition_skill.py
│       ├── anomaly_detection_skill.py
│       ├── compliance_skill.py
│       └── carbon_optimization_skill.py
│
├── core/                       Simulation + economy + infrastructure
│   ├── config.py               Env-driven Pydantic config
│   ├── models.py               Data models (agents, ticks, allocations)
│   ├── simulation_engine.py    Canonical tick loop (v1)
│   ├── simulation_engine_v2.py v2 with multicloud + digital twin wired in
│   ├── economy_engine.py       Pricing, budgeting, SLA penalties
│   ├── communication_layer.py  Pub/sub inter-agent messaging
│   ├── streaming_layer.py      Partitioned streaming bus
│   ├── multicloud_engine.py    AWS/Azure/GCP arbitrage scoring
│   └── digital_twin.py         Shadow simulation for what-if analysis
│
├── agents/                     13 autonomous agents
│   ├── base_agent.py
│   ├── service_agents.py       Fraud, Payments, Analytics, MLTraining
│   ├── cost_controller.py
│   ├── reliability_agent.py
│   ├── allocator_agent.py
│   ├── mediator_agent.py
│   ├── predictor_agent.py
│   ├── red_team_agent.py
│   ├── sustainability_agent.py
│   ├── compliance_agent.py
│   └── coalition_broker.py
│
├── memory/
│   ├── memory_manager.py       SQLite event + decision store
│   └── vector_memory.py        TF-IDF semantic index
│
├── api/
│   ├── main.py                 FastAPI app + agent wiring
│   ├── routes.py               REST + WebSocket routes
│   └── ws_manager.py           WebSocket broadcast manager
│
├── frontend/
│   └── index.html              Single-file React 18 + D3 + Chart.js dashboard
│
├── data/
│   ├── scenarios.json          5 preset scenarios
│   └── initial_state.json      Default initial state
│
├── tests/                      40+ pytest tests
│   ├── conftest.py             Fixtures (mock client, registry, state)
│   ├── test_skills.py
│   ├── test_agents.py
│   ├── test_economy.py
│   ├── test_simulation.py
│   └── test_memory.py
│
├── aws/
│   ├── template.yaml           SAM / CloudFormation template
│   └── DEPLOY.md               Deployment walkthrough
│
├── requirements.txt
├── .env.example
└── run.sh
```

---

## 13. AWS Deployment

```bash
brew install aws-sam-cli
cd aws
sam deploy --guided
```

The provided template provisions:

- **Lambda** — the FastAPI app behind API Gateway (with WebSocket support)
- **DynamoDB** — replaces SQLite in production for agent memory
- **SQS** — buffers agent events for decoupled processing
- **S3** — stores historical audit snapshots
- **CloudWatch** — structured logs + skill-latency metrics

Full walkthrough in `aws/DEPLOY.md`.

### 13.1 Live Deployment (v1.1)

Aegis is live on AWS in a fully serverless configuration. See [`walkthrough.md`](walkthrough.md) for the deployment report.

| Component | Value |
|-----------|-------|
| **Live Dashboard** | http://aegis-dev-089029532020.s3-website-us-east-1.amazonaws.com |
| **API Gateway** | `https://25q9m595m8.execute-api.us-east-1.amazonaws.com/dev` |
| **Region** | `us-east-1` |
| **Stack Name** | `aegis-stack` |
| **DynamoDB Table** | `archon-memory-dev` |
| **Build Tool** | AWS SAM CLI (manual `lambda_package/` for dependency compatibility) |

**Deployed topology**

- **Frontend (S3 static website)** — bucket `aegis-dev-089029532020` with public access enabled via Bucket Policy + `PublicAccessBlock` relaxation. The browser polls the API Lambda for state and drives the live dashboard. **Cost: $0** (Free Tier).
- **API Backend (Lambda)** — FastAPI wrapped with **Mangum** so the existing ASGI app runs natively inside a Lambda handler. Invoked through API Gateway REST. **Cost: pay-per-request**, $0 for the first 1M invocations/month.
- **Simulation Processor (Lambda)** — a separate function triggered by an **EventBridge schedule every 1 minute**. Each invocation performs exactly one simulation tick (the 15-phase negotiation loop), persists the resulting state and agent memory to DynamoDB, and returns. This decouples the tick cadence from user traffic — the dashboard reflects the latest persisted tick whenever a user opens it.
- **Persistence (DynamoDB)** — `archon-memory-dev` stores simulation state and agent memory (decisions/events) in a single table with a schema designed for the SQLite-like access patterns the local development version uses.

**Using the live deployment**

1. Open the live dashboard URL above.
2. Click **Start Simulation** — the browser begins polling the Lambda API for state updates.
3. EventBridge advances the tick every 60 seconds; DynamoDB becomes the source of truth and the dashboard renders the most recent persisted tick.

---

## 14. Extending Aegis

| To add... | Do this |
|-----------|---------|
| A new agent | Subclass `BaseAgent`, wire into `api/main.py`, add ring/edges in `frontend/index.html` |
| A new skill | Subclass `BaseSkill`, add schemas + system prompt, add a `MockClaudeClient` generator, register in `SkillRegistry` |
| A new scenario | Add entry to `data/scenarios.json` + a card in the frontend scenarios list |
| A new resource type | Add to `core/config.py`, extend `EconomyEngine`, update skill schemas |
| Semantic memory | `vector_memory.py` is already TF-IDF; swap for ChromaDB or pgvector as needed |

---

## 15. Roadmap

- [x] 13-agent core economy
- [x] 12-skill Claude Skills layer
- [x] Shapley-value coalition formation
- [x] Multi-cloud arbitrage (AWS/Azure/GCP)
- [x] Red-team adversarial agent
- [x] Real-time WebSocket dashboard
- [x] Audit + playbook pages
- [ ] Reinforcement-learning replacement for `bid_multiplier` updates
- [ ] Fine-tuned skill-specific models (replace per-skill)
- [ ] Multi-tenant isolation
- [ ] Kafka-backed streaming partitions (scaffolding exists in `streaming_layer.py`)
- [ ] Digital-twin counterfactual replay for regulatory audit

---

## 16. Contributing

Contributions welcome. The bar is:

1. New skills must have input + output JSON Schemas and a unit test with golden I/O.
2. New agents must subclass `BaseAgent` and not contain reasoning logic — route every decision through a skill.
3. All PRs must keep `pytest tests/ -v` green and add tests for new behavior.

Open an issue to discuss larger changes before starting a PR.

---

## 17. License
Copyright (c) 2026 Vivek Kommareddy

All rights reserved.

This software and associated documentation files (the "Software") are the exclusive property of the author.

No permission is granted to use, copy, modify, merge, publish, distribute, sublicense, or sell copies of the Software without explicit prior written consent from the author.

Any individual or organization wishing to use this Software must contact the author to obtain a commercial or usage license.

Unauthorized use is strictly prohibited.

For licensing inquiries, contact: kommareddyvivek27@gmail.com

---

<div align="center">

**✦ ARCHITECTED BY VIVEK KOMMAREDDY ✦**

---

<p align="center"><sub>Built with Claude, FastAPI, and a lot of game theory.</sub></p>
