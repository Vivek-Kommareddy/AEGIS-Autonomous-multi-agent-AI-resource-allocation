#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# ARCHON — One-command startup for Mac
# Usage:  chmod +x run.sh && ./run.sh
# ─────────────────────────────────────────────────────────────────────────────
set -e
cd "$(dirname "$0")"   # always run from the archon/ directory

CYAN='\033[0;36m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
RED='\033[0;31m';  BOLD='\033[1m';     NC='\033[0m'

echo ""
echo -e "${CYAN}${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${CYAN}${BOLD}  ⚡ AEGIS v2 — Autonomous Resource Intelligence${NC}"
echo -e "${CYAN}${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# ── Python check ──────────────────────────────────────────────────────────────
if ! command -v python3 &>/dev/null; then
  echo -e "${RED}❌  Python 3 not found. Install from https://python.org${NC}"
  exit 1
fi
PY_VER=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo -e "  ${GREEN}✓${NC} Python ${PY_VER}"

# ── Virtual environment ───────────────────────────────────────────────────────
if [ ! -d "venv" ]; then
  echo -e "  ${YELLOW}Creating virtual environment…${NC}"
  python3 -m venv venv
fi
source venv/bin/activate
echo -e "  ${GREEN}✓${NC} Virtual environment active"

# ── Install / upgrade dependencies ────────────────────────────────────────────
echo -e "  ${YELLOW}Installing dependencies…${NC}"
pip install -q --upgrade pip
pip install -q -r requirements.txt
echo -e "  ${GREEN}✓${NC} Dependencies ready"

# ── Copy .env if missing ──────────────────────────────────────────────────────
if [ ! -f ".env" ]; then
  cp .env.example .env
  echo -e "  ${GREEN}✓${NC} .env created (mock Claude — no API key needed)"
fi

# ── Fresh start option ────────────────────────────────────────────────────────
if [ "$1" == "--fresh" ]; then
  rm -f archon_memory.db
  echo -e "  ${GREEN}✓${NC} Memory database cleared"
fi

# ── Quick import check ────────────────────────────────────────────────────────
echo -e "  ${YELLOW}Running startup check…${NC}"
python3 -c "
import sys; sys.path.insert(0,'.')
from claude_skills import SkillRegistry, get_claude_client
from core.simulation_engine_v2 import SimulationEngineV2
from agents.predictor_agent import PredictorAgent
print('  startup check passed')
" || { echo -e "${RED}❌ Startup check failed. See errors above.${NC}"; exit 1; }
echo -e "  ${GREEN}✓${NC} All imports OK"

# ── Print access URLs ─────────────────────────────────────────────────────────
echo ""
echo -e "${CYAN}${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "  🌐  Dashboard : ${GREEN}http://localhost:8000${NC}"
echo -e "  📖  API Docs  : ${GREEN}http://localhost:8000/docs${NC}"
echo -e "  📡  WebSocket : ${GREEN}ws://localhost:8000/ws${NC}"
echo -e "  🤖  Claude    : ${YELLOW}MOCK mode (no API key needed)${NC}"
echo ""
echo -e "  After opening the dashboard, click ${GREEN}▶ Start${NC} to begin."
echo -e "${CYAN}${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# ── Start server (no --reload to avoid file-watcher instability) ──────────────
python3 -m uvicorn api.main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --log-level info
