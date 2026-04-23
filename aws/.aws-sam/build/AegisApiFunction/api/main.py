"""
ARCHON v2 FastAPI Application — All next-gen components wired together.
"""

from __future__ import annotations
import logging, os, sys
from contextlib import asynccontextmanager

try:
    import uvicorn
except ImportError:
    uvicorn = None
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.config import config
from core.economy_engine import EconomyEngine
from core.communication_layer import CommunicationLayer
from core.multicloud_engine import MultiCloudEngine
from core.digital_twin import DigitalTwin
from core.streaming_layer import ARCHONStreamBus
from core.simulation_engine_v2 import SimulationEngineV2
from memory.memory_manager import MemoryManager
from memory.vector_memory import VectorMemory
from claude_skills import SkillRegistry, get_claude_client
from agents.service_agents import FraudDetectionAgent, PaymentsAPIAgent, AnalyticsAgent, MLTrainingAgent
from agents.cost_controller import CostControllerAgent
from agents.reliability_agent import ReliabilityAgent
from agents.allocator_agent import AllocatorAgent
from agents.mediator_agent import MediatorAgent
from agents.predictor_agent import PredictorAgent
from agents.red_team_agent import RedTeamAgent
from agents.sustainability_agent import SustainabilityAgent
from agents.compliance_agent import ComplianceAgent
from agents.coalition_broker import CoalitionBrokerAgent
from api.ws_manager import WebSocketManager
from api.routes import build_routes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ── Global instances ──────────────────────────────────────────────────────────
memory_manager  = MemoryManager()
vector_memory   = VectorMemory()
claude_client   = get_claude_client()
skill_registry  = SkillRegistry(claude_client)
economy_engine  = EconomyEngine()
comm_layer      = CommunicationLayer()
multicloud_eng  = MultiCloudEngine(cost_weight=0.55, carbon_weight=0.35, latency_weight=0.10)
digital_twin    = DigitalTwin()
stream_bus      = ARCHONStreamBus(partitions_per_topic=3)
ws_manager      = WebSocketManager()


def build_agents():
    args = (skill_registry, memory_manager)
    return [
        # Service agents
        FraudDetectionAgent(*args),
        PaymentsAPIAgent(*args),
        AnalyticsAgent(*args),
        MLTrainingAgent(*args),
        # Control agents
        CostControllerAgent(*args),
        ReliabilityAgent(*args),
        AllocatorAgent(*args),
        MediatorAgent(*args),
        # Next-gen agents
        PredictorAgent(*args),
        RedTeamAgent(*args),
        SustainabilityAgent(*args),
        ComplianceAgent(*args),
        CoalitionBrokerAgent(*args),
    ]


agents = build_agents()

sim_engine = SimulationEngineV2(
    agents=agents,
    economy_engine=economy_engine,
    comm_layer=comm_layer,
    multicloud_engine=multicloud_eng,
    digital_twin=digital_twin,
    stream_bus=stream_bus,
    broadcast_fn=ws_manager.broadcast,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("━" * 60)
    logger.info("  ⚡ AEGIS v2 — Next-Gen Autonomous Resource Economy")
    logger.info("━" * 60)
    logger.info(f"  Claude:      {'REAL API' if not claude_client.is_mock else 'MOCK (zero cost)'}")
    logger.info(f"  Skills:      {len(skill_registry.list_all())} registered (12 total)")
    logger.info(f"  Agents:      {len(agents)} ({sum(1 for a in agents if a.role=='service')} service + {sum(1 for a in agents if a.role not in ('service',))} control/next-gen)")
    logger.info(f"  Multi-Cloud: AWS + Azure + GCP arbitrage")
    logger.info(f"  Digital Twin: shadow sim active")
    logger.info(f"  Streaming:   Kafka-style bus (3 partitions/topic)")
    logger.info(f"  Memory:      SQLite (long-term) + TF-IDF Vector (semantic)")
    logger.info(f"  Dashboard:   http://localhost:{config.api_port}")
    logger.info("━" * 60)

    await memory_manager.initialize()
    logger.info("  ✅ All systems nominal — ready to simulate")
    yield

    await sim_engine.stop()
    logger.info("ARCHON v2 shut down cleanly.")


app = FastAPI(
    title="ARCHON v2 — Next-Gen Enterprise Resource Economy",
    version="2.0.0",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

api_router = build_routes(sim_engine, ws_manager, skill_registry, memory_manager, economy_engine)
app.include_router(api_router)

# Extra v2 endpoints
from fastapi import APIRouter
v2 = APIRouter()

@v2.get("/api/speed")
async def get_speed():
    return {"tick_interval_seconds": config.tick_interval_seconds}

@v2.post("/api/speed/{seconds}")
async def set_speed(seconds: float):
    clamped = max(1.0, min(30.0, seconds))
    config.tick_interval_seconds = clamped
    return {"tick_interval_seconds": clamped, "status": "updated"}

@v2.get("/api/multicloud")
async def multicloud_summary():
    return multicloud_eng.get_system_summary(sim_engine.state.tick)

@v2.get("/api/twin")
async def twin_summary():
    return digital_twin.get_summary()

@v2.get("/api/stream")
async def stream_metrics():
    return {"metrics": stream_bus.get_metrics(), "recent": stream_bus.get_recent_events(limit=30)}

@v2.get("/api/vector-memory/stats")
async def vector_stats():
    return vector_memory.get_stats()

@v2.get("/api/vector-memory/search")
async def vector_search(agent_id: str, query: str, top_k: int = 5):
    results = vector_memory.search(agent_id, query, top_k=top_k)
    return {"results": [{"tick": r.entry.tick, "similarity": r.similarity, "text": r.entry.text,
                          "satisfaction_pct": r.entry.satisfaction_pct} for r in results]}

@v2.get("/api/red-team")
async def red_team_summary():
    rt = next((a for a in agents if a.role == "red_team"), None)
    return rt.vulnerability_summary if rt else {}

@v2.get("/api/compliance")
async def compliance_summary():
    ca = next((a for a in agents if a.role == "compliance"), None)
    return ca.compliance_summary if ca else {}

@v2.get("/api/sustainability")
async def sustainability_summary():
    sa = next((a for a in agents if a.role == "sustainability"), None)
    return sa.esg_summary if sa else {}

@v2.get("/api/coalitions")
async def coalitions_summary():
    cb = next((a for a in agents if a.role == "coalition_broker"), None)
    return cb.coalition_summary if cb else {}

@v2.post("/api/scenario/{name}")
async def apply_scenario(name: str):
    """Load a preset scenario, apply config changes, and reset the simulation."""
    import json
    from pathlib import Path
    scenarios_file = Path(__file__).parent.parent / "data" / "scenarios.json"
    try:
        with open(scenarios_file) as f:
            data = json.load(f)
    except Exception as e:
        return {"status": "error", "error": str(e)}

    scenario = next((s for s in data.get("scenarios", []) if s["name"] == name), None)
    if not scenario:
        return {"status": "error", "error": f"Scenario '{name}' not found"}

    overrides = scenario.get("config_overrides", {})
    for key, val in overrides.items():
        lk = key.lower()
        if lk == "max_ticks":        config.max_ticks = int(val)
        elif lk == "budget_per_tick": config.budget_per_tick = float(val)
        elif lk == "total_cpu":       config.total_cpu = int(val)
        elif lk == "total_gpu":       config.total_gpu = int(val)
        elif lk == "simulation_speed":config.simulation_speed = float(val)

    # Reset the simulation with new config
    try:
        await sim_engine.reset()
    except Exception as e:
        logger.warning(f"Reset during scenario load: {e}")
    try:
        await memory_manager.clear_all()
    except Exception as e:
        logger.warning(f"Memory clear during scenario load: {e}")

    return {
        "status": "applied",
        "scenario_name": name,
        "description": scenario.get("description", ""),
        "applied_overrides": overrides,
    }


@v2.post("/api/inject/anomaly")
async def inject_anomaly():
    """Force an anomaly on the next tick (Red Team will detect it)."""
    await stream_bus.publish_alert(
        "🧪 Test anomaly injected — Red Team will flag on next tick",
        "HIGH", sim_engine.state.tick, "test_injection"
    )
    await comm_layer.broadcast_event(
        sim_engine.state.tick, "test_injection", "ANOMALY",
        "🧪 TEST INJECTION: Anomaly spike queued — watch Red Team react",
    )
    return {"status": "anomaly_queued", "tick": sim_engine.state.tick}


@v2.post("/api/inject/budget_drop")
async def inject_budget_drop():
    """Halve remaining budget — triggers Cost Controller + cuts."""
    before = sim_engine.state.budget_remaining
    sim_engine.state.budget_remaining *= 0.5
    await stream_bus.publish_alert(
        f"🧪 Budget halved ({before:.0f} → {sim_engine.state.budget_remaining:.0f})",
        "CRITICAL", sim_engine.state.tick, "test_injection"
    )
    await comm_layer.broadcast_event(
        sim_engine.state.tick, "test_injection", "BUDGET",
        f"🧪 TEST INJECTION: Budget halved. Watch Cost Controller react.",
    )
    return {"status": "budget_halved",
            "before": round(before, 2),
            "after": round(sim_engine.state.budget_remaining, 2)}


@v2.post("/api/inject/load_spike")
async def inject_load_spike():
    """Simulate a traffic spike — Predictor should flag demand rising."""
    await comm_layer.broadcast_event(
        sim_engine.state.tick, "test_injection", "REQUEST",
        "🧪 TEST INJECTION: Load spike — demand rising across all services",
    )
    return {"status": "spike_injected", "tick": sim_engine.state.tick}


@v2.post("/api/inject/sla_breach")
async def inject_sla_breach():
    """Force an SLA breach on fraud_detection to see Reliability Agent react."""
    if "fraud_detection" in sim_engine.state.agents:
        sim_engine.state.agents["fraud_detection"].satisfaction_pct = 55.0
        sim_engine.state.agents["fraud_detection"].sla_breaches += 1
        sim_engine.state.total_sla_breaches += 1
    await stream_bus.publish_alert(
        "🧪 SLA breach forced on fraud_detection", "CRITICAL",
        sim_engine.state.tick, "test_injection"
    )
    await comm_layer.broadcast_event(
        sim_engine.state.tick, "test_injection", "SLA_WARNING",
        "🧪 TEST INJECTION: Fraud Detection SLA breach forced",
    )
    return {"status": "sla_breach_injected"}


app.include_router(v2)

if __name__ == "__main__" and uvicorn:
    uvicorn.run("api.main:app", host=config.api_host, port=config.api_port, reload=False)
