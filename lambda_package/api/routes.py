"""
ARCHON REST API Routes.

Endpoints:
  GET  /health                    — health check
  GET  /api/state                 — current simulation state
  POST /api/simulation/start      — start simulation
  POST /api/simulation/pause      — pause/resume simulation
  POST /api/simulation/stop       — stop simulation
  POST /api/simulation/reset      — reset simulation
  GET  /api/agents                — all agent snapshots
  GET  /api/agents/{agent_id}     — single agent detail + memory
  GET  /api/skills                — list all registered Claude Skills
  GET  /api/economy               — economy/pricing info
  GET  /api/messages              — recent agent communication feed
  GET  /api/scenarios             — available scenarios
  POST /api/scenarios/{name}      — load a scenario
  WS   /ws                        — WebSocket for real-time state push
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

logger = logging.getLogger(__name__)

router = APIRouter()


def build_routes(sim_engine, ws_manager, skill_registry, memory_manager, economy_engine):
    """
    Factory that returns an APIRouter with all routes wired up.
    Called from main.py with the live instances.
    """

    # ── WebSocket ───────────────────────────────────────────────────────────
    @router.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket):
        await ws_manager.connect(ws)
        # Immediately send current state on connect
        try:
            state = sim_engine.get_state()
            await ws.send_text(json.dumps(state))
            while True:
                # Keep alive — client sends pings
                await ws.receive_text()
        except WebSocketDisconnect:
            ws_manager.disconnect(ws)

    # ── Health ──────────────────────────────────────────────────────────────
    @router.get("/health")
    async def health():
        return {
            "status": "ok",
            "simulation_running": sim_engine.state.is_running,
            "tick": sim_engine.state.tick,
            "ws_clients": ws_manager.connection_count,
        }

    # ── Simulation State ─────────────────────────────────────────────────────
    @router.get("/api/state")
    async def get_state():
        return sim_engine.get_state()

    # ── Simulation Control ───────────────────────────────────────────────────
    @router.post("/api/simulation/start")
    async def start_simulation():
        if sim_engine.state.is_running:
            return {"status": "already_running", "tick": sim_engine.state.tick}
        await sim_engine.start()
        return {"status": "started", "tick": sim_engine.state.tick}

    @router.post("/api/simulation/pause")
    async def toggle_pause():
        if sim_engine.state.is_paused:
            await sim_engine.resume()
            return {"status": "resumed"}
        else:
            await sim_engine.pause()
            return {"status": "paused"}

    @router.post("/api/simulation/stop")
    async def stop_simulation():
        await sim_engine.stop()
        return {"status": "stopped", "tick": sim_engine.state.tick}

    @router.post("/api/simulation/reset")
    async def reset_simulation():
        await sim_engine.reset()
        await memory_manager.clear_all()
        return {"status": "reset"}

    # ── Agents ───────────────────────────────────────────────────────────────
    @router.get("/api/agents")
    async def list_agents():
        return {
            agent_id: snapshot.model_dump()
            for agent_id, snapshot in sim_engine.state.agents.items()
        }

    @router.get("/api/agents/{agent_id}")
    async def get_agent(agent_id: str):
        if agent_id not in sim_engine.state.agents:
            raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found")
        snapshot = sim_engine.state.agents[agent_id]
        recent_memory = await memory_manager.get_recent(agent_id, limit=10)
        return {
            "snapshot": snapshot.model_dump(),
            "memory": recent_memory,
            "all_decisions": await memory_manager.get_all_decisions(agent_id),
        }

    # ── Skills ───────────────────────────────────────────────────────────────
    @router.get("/api/skills")
    async def list_skills():
        return {
            "skills": skill_registry.list_all(),
            "total": len(skill_registry.list_all()),
            "using_mock": True,  # updated by main.py
        }

    # ── Economy ──────────────────────────────────────────────────────────────
    @router.get("/api/economy")
    async def get_economy():
        state = sim_engine.state
        return {
            "price_sheet": economy_engine.get_price_sheet(),
            "budget_total": state.budget_total,
            "budget_remaining": round(state.budget_remaining, 2),
            "budget_spent_total": round(state.budget_spent_total, 2),
            "cost_per_tick": state.cost_per_tick,
            "total_sla_breaches": state.total_sla_breaches,
            "total_disputes_resolved": state.total_disputes_resolved,
        }

    # ── Messages Feed ─────────────────────────────────────────────────────────
    @router.get("/api/messages")
    async def get_messages():
        # Access comm_layer via sim_engine
        return {
            "messages": sim_engine.comm.get_recent_messages(50),
            "total": len(sim_engine.comm._message_log),
        }

    # ── Scenarios ────────────────────────────────────────────────────────────
    @router.get("/api/scenarios")
    async def list_scenarios():
        scenarios_file = Path(__file__).parent.parent / "data" / "scenarios.json"
        if not scenarios_file.exists():
            return {"scenarios": []}
        with open(scenarios_file) as f:
            return {"scenarios": json.load(f).get("scenarios", [])}

    # ── Dashboard (serve HTML) ────────────────────────────────────────────────
    @router.get("/")
    async def serve_dashboard():
        dashboard = Path(__file__).parent.parent / "frontend" / "index.html"
        if dashboard.exists():
            return FileResponse(str(dashboard))
        return {"message": "ARCHON API is running. Dashboard at /frontend/index.html"}

    return router
