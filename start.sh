#!/bin/bash
# TechCorp ERP — Start all services with live log tailing
# Usage: ./start.sh

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

# Sanity check
if [ ! -f ".venv/bin/python" ] || [ ! -f "mcp/.venv/bin/python" ]; then
  echo "Virtual environments not found. Run: bash setup.sh"
  exit 1
fi

# ── Colors ───────────────────────────────────────────────────────────
BLUE='\033[0;34m'
GREEN='\033[0;32m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BOLD='\033[1m'
NC='\033[0m'

log() { echo -e "${CYAN}[start.sh]${NC} $*"; }

# ── Kill stale processes on our ports ────────────────────────────────
kill_port() {
  local pid
  pid=$(lsof -ti tcp:"$1" 2>/dev/null)
  if [ -n "$pid" ]; then
    log "Killing stale process on port $1 (PID $pid)"
    kill -9 $pid 2>/dev/null
    sleep 0.5
  fi
}

log "Clearing ports 5005, 5006, 3001…"
kill_port 5005
kill_port 5006
kill_port 3001

# ── Clear old log files ───────────────────────────────────────────────
> /tmp/erp_api.log
> /tmp/erp_mcp.log
> /tmp/erp_ui.log

# ── Start services ────────────────────────────────────────────────────
log "Starting ${BOLD}FastAPI${NC} on port 5005…"
.venv/bin/python -m uvicorn api.main:app --port 5005 --reload \
  >> /tmp/erp_api.log 2>&1 &
API_PID=$!

log "Starting ${BOLD}MCP Server${NC} on port 5006…"
mcp/.venv/bin/python mcp/server.py \
  >> /tmp/erp_mcp.log 2>&1 &
MCP_PID=$!

log "Starting ${BOLD}React UI${NC} on port 3001…"
(cd webui && npm run dev -- --port 3001) \
  >> /tmp/erp_ui.log 2>&1 &
UI_PID=$!

# Wait for API to be ready (up to 10s)
log "Waiting for API to be ready…"
for i in $(seq 1 20); do
  if curl -s http://localhost:5005/ > /dev/null 2>&1; then
    log "${GREEN}API is up!${NC}"
    break
  fi
  sleep 0.5
done

echo ""
echo -e "${BOLD}════════════════════════════════════════════════${NC}"
echo -e "  ${GREEN}${BOLD}TechCorp ERP is running!${NC}"
echo ""
echo -e "  ${BOLD}UI${NC}   → ${CYAN}http://localhost:3001${NC}"
echo -e "  ${BOLD}API${NC}  → ${CYAN}http://localhost:5005${NC}"
echo -e "  ${BOLD}Docs${NC} → ${CYAN}http://localhost:5005/docs${NC}"
echo -e "  ${BOLD}MCP${NC}  → ${CYAN}http://localhost:5006/sse${NC}"
echo ""
echo -e "  PIDs: API=$API_PID  MCP=$MCP_PID  UI=$UI_PID"
echo -e "${BOLD}════════════════════════════════════════════════${NC}"
echo ""
echo -e "  ${YELLOW}Live logs below${NC} — Ctrl+C stops everything."
echo ""

# ── Live log tail with color-coded prefixes ───────────────────────────
# Pipe each service's log through sed to add a colored prefix tag.
tail -f /tmp/erp_api.log | sed "s/^/${BLUE}[API]${NC} /" &
TAIL_API=$!

tail -f /tmp/erp_mcp.log | sed "s/^/${PURPLE}[MCP]${NC} /" &
TAIL_MCP=$!

tail -f /tmp/erp_ui.log | sed "s/^/${GREEN}[UI] ${NC} /" &
TAIL_UI=$!

# ── Cleanup on Ctrl+C ────────────────────────────────────────────────
cleanup() {
  echo ""
  log "${RED}Stopping all services…${NC}"
  kill $API_PID $MCP_PID $UI_PID 2>/dev/null
  kill $TAIL_API $TAIL_MCP $TAIL_UI 2>/dev/null
  kill_port 5005; kill_port 5006; kill_port 3001
  log "Done. Bye!"
  exit 0
}
trap cleanup INT TERM

wait $API_PID
