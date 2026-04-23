import os
import json
import asyncio
import logging
from mangum import Mangum
from api.main import app, sim_engine, agents, memory_manager, ws_manager
from core.models import SimulationState
import boto3

logger = logging.getLogger(__name__)

# DynamoDB for global state persistence
DYNAMODB_TABLE = os.getenv("DYNAMODB_TABLE")
dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(DYNAMODB_TABLE) if DYNAMODB_TABLE else None

# Mangum wrapper for FastAPI
api_handler = Mangum(app, lifespan="off")

async def load_state():
    if not table:
        return None
    try:
        response = table.get_item(Key={"agent_id": "GLOBAL", "tick": -1})
        if "Item" in response:
            data = json.loads(response["Item"]["data"])
            return SimulationState(**data)
    except Exception as e:
        logger.error(f"Failed to load state: {e}")
    return None

async def save_state(state: SimulationState):
    if not table:
        return
    try:
        table.put_item(Item={
            "agent_id": "GLOBAL",
            "tick": -1,
            "type": "system_state",
            "data": state.model_dump_json(),
            "updated_at": int(asyncio.get_event_loop().time())
        })
    except Exception as e:
        logger.error(f"Failed to save state: {e}")

def handler(event, context):
    """
    Entry point for the scheduled tick function (EventBridge).
    Runs one simulation tick and persists state.
    """
    loop = asyncio.get_event_loop()
    return loop.run_until_complete(_tick_logic())

async def _tick_logic():
    await memory_manager.initialize()
    state = await load_state()
    
    if not state:
        logger.info("No existing state found, initializing new simulation.")
        state = sim_engine.state
    else:
        # Sync engine state with persistent state
        sim_engine.state = state

    if not state.is_running or state.is_paused:
        logger.info("Simulation is not running or is paused. Skipping tick.")
        return {"status": "skipped", "reason": "not_running_or_paused"}

    if state.tick >= state.max_ticks:
        logger.info("Simulation reached max ticks. Stopping.")
        state.is_running = False
        await save_state(state)
        return {"status": "finished"}

    # Run one tick
    logger.info(f"Running tick {state.tick} in Lambda...")
    await sim_engine._run_tick(state.tick)
    
    # Increment tick (SimulationEngineV2._run_loop usually does this, but we're calling _run_tick)
    # Actually _run_tick doesn't increment the tick in SimulationEngineV2, the loop does.
    sim_engine.state.tick += 1
    
    # Save updated state
    await save_state(sim_engine.state)
    
    return {
        "status": "success",
        "tick": sim_engine.state.tick,
        "efficiency": sim_engine.state.overall_efficiency_pct
    }

# Patching some API routes might be needed if they rely on in-memory state
# but for now, this should work for basic deployment.
