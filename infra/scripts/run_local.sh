#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════
# SVANI — Quick Local Run (no Docker required)
# For hackathon demo / development
# ═══════════════════════════════════════════════════════════════════════

GREEN='\033[0;32m'; CYAN='\033[0;36m'; YELLOW='\033[1;33m'; NC='\033[0m'
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

echo -e "${CYAN}SVANI — Local Dev Start${NC}"
echo ""

# Check Python
if ! command -v python3 &>/dev/null; then
    echo -e "${YELLOW}Python3 not found. Install Python 3.11+${NC}"; exit 1
fi

# Check Node
if ! command -v node &>/dev/null; then
    echo -e "${YELLOW}Node not found. Install Node.js 20+${NC}"; exit 1
fi

# ── Backend ─────────────────────────────────────────────────────────────
echo -e "${GREEN}[1/3] Starting Backend (FastAPI + Whisper)...${NC}"
cd "$ROOT/backend"

if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
    pip install -q -r requirements.txt
else
    source venv/bin/activate
fi

# Use mock mode if Ollama not running
if ! curl -s http://localhost:11434/api/tags &>/dev/null; then
    echo -e "${YELLOW}  Ollama not running — enabling mock LLM mode${NC}"
    export USE_MOCK_LLM=true
fi

# Copy env if missing
[ ! -f ".env" ] && cp "$ROOT/.env.example" .env

uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
echo -e "${GREEN}  Backend PID: $BACKEND_PID${NC}"

sleep 3

# ── Dashboard ────────────────────────────────────────────────────────────
echo -e "${GREEN}[2/3] Starting Agent Dashboard...${NC}"
cd "$ROOT/dashboard"
[ ! -d "node_modules" ] && npm install -q
npm run dev &
DASH_PID=$!

# ── Frontend ─────────────────────────────────────────────────────────────
echo -e "${GREEN}[3/3] Starting Citizen Portal...${NC}"
cd "$ROOT/frontend"
[ ! -d "node_modules" ] && npm install -q
npm run dev &
FRONT_PID=$!

echo ""
echo -e "${GREEN}═══════════════════════════════════════════════${NC}"
echo -e "${GREEN}  SVANI is running!${NC}"
echo -e "${GREEN}═══════════════════════════════════════════════${NC}"
echo ""
echo -e "  🌐 Citizen Portal:  ${CYAN}http://localhost:3000${NC}"
echo -e "  📊 Agent Dashboard: ${CYAN}http://localhost:3001${NC}"
echo -e "  📡 API + Docs:      ${CYAN}http://localhost:8000/docs${NC}"
echo ""
echo -e "${YELLOW}Press Ctrl+C to stop all services${NC}"

trap "kill $BACKEND_PID $DASH_PID $FRONT_PID 2>/dev/null; echo 'Stopped.'" EXIT
wait
